"""Le long cours : la mesure du contexte d'une carte, la relève au seuil, le remplissage.

Hermes ne publie pas la taille de la fenêtre du modèle au flux : le nombre de compactions
`summarize` d'une carte (une par franchissement du seuil natif, `compression.threshold`) en tient
lieu (EX-239). Au seuil, la carte est relevée par un exécutant neuf, qui reprend par le carnet
(EX-240). Le remplissage en jetons (P39) est une alerte N4, une fois par carte. La compaction que
la relève doit poser dans le `config.yaml` de chaque profil exécutant est déclarée ici.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from empire_harnais import carnet as CARNET
from empire_harnais import config
from empire_harnais.carnet import CarnetRefuse

from . import arrets, cles, lectures
from .actes import Jeu, Prevu
from .enlisement import _ABSENTE, ACTIVES, FERMEES, Executer, Passage, _lire
from .tableau import Board

SOURCE = "empire_contexte"
SORTE_RELEVE = "releve_contexte"
SORTE_REMPLISSAGE = "remplissage"


@dataclass(frozen=True)
class Mesure:
    compactions: int
    tokens: int | None


def mesurer(reglages: dict[str, Any], cartes: dict[str, str]) -> dict[str, Mesure]:
    """La mesure de chaque carte donnée (`{carte: board}`), lue au flux."""
    compactions = dict.fromkeys(cartes, 0)
    tokens: dict[str, int | None] = dict.fromkeys(cartes)
    for ligne in lectures.lignes_du_flux(reglages):
        carte = lectures.de_la_carte(ligne, cartes)
        if carte is None:
            continue
        if ligne.get("type") == "compaction" and ligne.get("statut") == "summarize":
            compactions[carte] += 1
        elif ligne.get("type") == "appel_modele":
            lu = ligne.get("tokens_entree")
            ok = isinstance(lu, int) and not isinstance(lu, bool)
            tokens[carte] = lu if ok else None
    return {c: Mesure(compactions[c], tokens[c]) for c in cartes}


def compaction_attendue(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les feuilles de Hermes que la relève pose dans le `config.yaml` de chaque profil."""
    return cles.compression(reglages)


def ecarts_compaction(
    reglages: dict[str, Any], config_profil: dict[str, Any]
) -> list[str]:
    """Une ligne par feuille attendue absente ou d'une autre valeur ; la clé, jamais la valeur."""
    ecarts = []
    for cle, voulue in compaction_attendue(reglages).items():
        lue = _lire(config_profil or {}, cle)
        if lue is _ABSENTE:
            ecarts.append(f"{cle} : absente du config.yaml du profil")
        elif lue != voulue or type(lue) is not type(voulue):
            ecarts.append(f"{cle} : autre valeur que celle d'empire.yaml")
    return ecarts


def verifier_compaction(
    reglages: dict[str, Any], lus: dict[str, dict[str, Any]]
) -> dict[str, list[str]]:
    """Les écarts de compaction de chaque profil lu (`{profil: config.yaml lu}`), que lit
    `empire enlisement garde-fous` (arbitrage 15). Rien quand `hermes.compression` n'est pas
    posée : la relève ne la pousse qu'alors (`releve/cles_hermes.py`, POUSSEES_PARTOUT)."""
    if config.valeur(reglages, "hermes.compression", None) is None:
        return {profil: [] for profil in lus}
    return {
        profil: [f"{e} ({profil})" for e in ecarts_compaction(reglages, lu)]
        for profil, lu in lus.items()
    }


def _corps(carte: str, board: str, n: int, chemin: str) -> str:
    pluriel = "s" if n > 1 else ""
    return (
        f"But : reprendre le travail de la carte {carte} (board {board}) "
        "dans un contexte neuf.\n"
        f"État : {n} compaction{pluriel} du contexte de {carte} ; le fil porte déjà "
        "le travail fait.\n"
        f"Consigne : fais ta prise de poste : relis la carte {carte} (kanban_show) et le "
        f"carnet {chemin}, lance `empire carnet fumee {chemin}`, puis reprends à la "
        "prochaine action du carnet."
    )


class _Passe:
    def __init__(self, reglages, memoire, memoire_suivi, executer):
        self.reglages = reglages
        self.releve = cles.compactions_avant_releve(reglages)
        self.seuil = cles.alerte_tokens(reglages)
        self.suivi = memoire_suivi or {}
        self.jeu = Jeu(reglages, memoire, executer, SOURCE)
        self.remplis = set(self.jeu.memoire.get("remplis", []))

    def memoire_neuve(self) -> dict:
        neuve = self.jeu.memoire | self.jeu.sections()
        return neuve | {"remplis": sorted(self.remplis)}

    def passer(self, board: Board) -> None:
        ouvertes = {
            c.ident: board.nom for c in board.cartes.values() if c.statut not in FERMEES
        }
        mesures = mesurer(self.reglages, ouvertes)
        assignes = None
        for carte in board.cartes.values():
            mesure = mesures.get(carte.ident)
            if mesure is None:
                continue
            self._remplissage(board.nom, carte.ident, mesure)
            if mesure.compactions < self.releve:
                continue
            if not arrets.libre_pour(
                "contexte_releve", board.nom, carte.ident, self.suivi
            ):
                continue
            cle = f"contexte-releve:{board.nom}:{carte.ident}"
            if not self.jeu.a_faire(cle):
                continue
            if assignes is None:
                assignes = lectures.assignes(self.reglages, board.nom)
            prevu = self._releve(
                board.nom, carte, mesure, cle, assignes.get(carte.ident)
            )
            if prevu is not None:
                self.jeu.jouer(prevu)

    def _remplissage(self, board: str, carte: str, mesure: Mesure) -> None:
        if self.seuil is None or mesure.tokens is None or mesure.tokens < self.seuil:
            return
        cle = f"contexte-remplissage:{board}:{carte}"
        if cle in self.remplis:
            return
        self.remplis.add(cle)
        texte = (
            f"Remplissage : la carte {carte} ({board}) a un contexte de {mesure.tokens} "
            f"jetons, au seuil de {self.seuil}."
        )
        alerte = {"niveau": "N4", "carte": carte, "board": board}
        self.jeu.alerter(alerte | {"sorte": SORTE_REMPLISSAGE, "texte": texte})

    def _releve(self, board, carte, mesure, cle, assigne) -> Prevu | None:
        try:
            chemin = str(CARNET.chemin_carnet(carte.ident, self.reglages))
        except CarnetRefuse:
            return None
        corps = _corps(carte.ident, board, mesure.compactions, chemin)
        commandes = [
            self.jeu.creer(
                board, f"Relève de {carte.ident} (contexte)", corps, cle, assigne
            )
        ]
        if carte.statut in ACTIVES:
            raison = f"Relève de contexte : {mesure.compactions} compactions de {carte.ident}."
            commandes.append(self.jeu.commande(board, "block", carte.ident, raison))
        texte = (
            f"Relève de contexte : la carte {carte.ident} ({board}), "
            f"{mesure.compactions} compactions, passe à un exécutant neuf"
        )
        return Prevu(
            SORTE_RELEVE, board, carte.ident, carte.ident, cle, tuple(commandes), "N3",
            texte, carte.ident, True,
        )  # fmt: skip


def agir(
    reglages: dict[str, Any],
    lus: list[tuple[Board, bool]],
    memoire: dict[str, Any],
    *,
    memoire_suivi: dict[str, Any] | None = None,
    executer: Executer | None = None,
) -> Passage:
    """Un passage : la relève au seuil et le remplissage, sur chaque board de production."""
    passe = _Passe(reglages, memoire, memoire_suivi, executer)
    for board, campagne in lus:
        if not campagne:
            passe.passer(board)
    jeu = passe.jeu
    return Passage(tuple(jeu.actes), tuple(jeu.alertes), passe.memoire_neuve())
