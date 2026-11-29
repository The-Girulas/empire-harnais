"""La relance unique d'une carte refusée (N30), puis l'alerte si elle l'est encore.

Une porte qui refuse une clôture bloque la carte et inscrit son refus au flux (`type: porte`,
`statut: bloque`, champ `porte`) et en commentaire natif. Une carte `blocked` que rien ne tient
(`arrets`) et qui a un refus est remise en jeu une fois, par `kanban unblock --reason` (Hermes
n'accepte que `blocked` ou `scheduled`, `hermes_cli/kanban_parser.py:331-334`). Une carte
refusée de nouveau après la relance donne une alerte N2, jamais une seconde relance. Une carte
au triage n'a pas de relance possible : une alerte N2.

Le partage avec la relance de C2 (`irreversible/relance.py`, arbitrage 15 du pilote) : C2 tient
les refus de porte au moment même (au premier, la raison en commentaire ; au second, la carte
bloquée en `needs_input`, que seul le principal lève). Cette relance-ci tient les cartes
bloquées d'une autre nature (`tasks.block_kind` : `dependency`, `capability`, `transient`, ou
rien) : une carte en `needs_input` n'est jamais remise en jeu ici, ni alertée de nouveau.
"""

from __future__ import annotations

from typing import Any

from . import arrets, lectures
from .actes import Jeu, Prevu
from .enlisement import Executer, Passage
from .tableau import Board

SOURCE = "empire_relance"
SORTES = ("relance", "refus_apres_relance", "relance_impossible")
# La nature que pose la relance de C2 au second refus : seul le principal la lève.
NATURE_DE_C2 = "needs_input"
LIMITE = 2000


def refus_de_porte(
    reglages: dict[str, Any], cartes: dict[str, str]
) -> dict[str, list[str]]:
    """Les `porte` des refus de chaque carte donnée (`{carte: board}`), dans l'ordre du flux ;
    une carte sans refus en est absente."""
    rendu: dict[str, list[str]] = {}
    for ligne in lectures.lignes_du_flux(reglages):
        carte = lectures.de_la_carte(ligne, cartes)
        porte = ligne.get("porte")
        if (
            carte is None
            or ligne.get("type") != "porte"
            or ligne.get("statut") != "bloque"
        ):
            continue
        if isinstance(porte, str):
            rendu.setdefault(carte, []).append(porte)
    return rendu


def _texte(portes: list[str]) -> str:
    distinctes = list(dict.fromkeys(portes))
    texte = (
        f"Relance de l'Empire : la carte a été refusée par {', '.join(distinctes)}. "
        "Le détail du refus est dans le commentaire du plugin sur la carte : lis-le, "
        "corrige ce qu'il demande, puis termine. C'est la seule relance : un nouveau "
        "refus ne sera pas relancé."
    )
    return texte[:LIMITE]


class _Passe:
    def __init__(self, reglages, memoire, memoire_suivi, executer):
        self.reglages, self.suivi = reglages, memoire_suivi or {}
        self.jeu = Jeu(reglages, memoire, executer, SOURCE)
        lire = self.jeu.memoire.get
        self.faites: dict[str, dict] = {
            k: dict(v) for k, v in dict(lire("faites", {})).items()
        }
        self.impossibles = set(lire("impossibles", []))

    def memoire_neuve(self) -> dict:
        neuve = self.jeu.memoire | self.jeu.sections() | {"faites": self.faites}
        return neuve | {"impossibles": sorted(self.impossibles)}

    def passer(self, board: Board) -> None:
        cartes = {c.ident: board.nom for c in board.cartes.values()}
        refus = refus_de_porte(self.reglages, cartes)
        for carte in board.cartes.values():
            portes = refus.get(carte.ident)
            if (
                carte.statut == "blocked"
                and board.natures.get(carte.ident) == NATURE_DE_C2
            ):
                continue  # tenue par la relance de C2 : le principal seul la lève
            if portes and carte.statut in ("blocked", "triage"):
                self._carte(board.nom, carte.ident, carte.statut, portes)

    def _carte(self, board: str, carte: str, statut: str, portes: list[str]) -> None:
        ici = f"{board}:{carte}"
        if ici in self.faites:
            self._apres(board, carte, self.faites[ici], len(portes))
        elif arrets.tenue_par(board, carte, self.suivi) is not None:
            return
        elif statut == "triage":
            self._impossible(board, carte)
        else:
            self._relancer(board, carte, portes)

    def _alerte(
        self, niveau: str, board: str, carte: str, sorte: str, texte: str
    ) -> None:
        alerte = {"niveau": niveau, "carte": carte, "board": board}
        self.jeu.alerter(alerte | {"sorte": sorte, "texte": texte})

    def _apres(self, board: str, carte: str, faite: dict, refus: int) -> None:
        if faite.get("alerte") or refus <= int(faite.get("refus", 0)):
            return
        faite["alerte"] = True
        texte = (
            f"Refusée de nouveau après la relance : la carte {carte} ({board}), "
            f"{refus} refus de porte ; aucune seconde relance."
        )
        self._alerte("N2", board, carte, "refus_apres_relance", texte)

    def _impossible(self, board: str, carte: str) -> None:
        ici = f"{board}:{carte}"
        if ici in self.impossibles:
            return
        self.impossibles.add(ici)
        texte = (
            f"Relance impossible : la carte {carte} ({board}) est au triage avec un refus "
            "de porte ; unblock ne prend pas une carte au triage."
        )
        self._alerte("N2", board, carte, "relance_impossible", texte)

    def _relancer(self, board: str, carte: str, portes: list[str]) -> None:
        cle = f"relance:{board}:{carte}"
        if not self.jeu.a_faire(cle):
            return
        commande = self.jeu.commande(
            board, "unblock", "--reason", _texte(portes), carte
        )
        texte = f"Relance : la carte {carte} ({board}) refusée {len(portes)} fois, remise en jeu"
        prevu = Prevu(
            "relance", board, carte, carte, cle, (commande,), "N3", texte, carte
        )
        if self.jeu.jouer(prevu).fait:
            self.faites[f"{board}:{carte}"] = {"refus": len(portes), "alerte": False}


def agir(
    reglages: dict[str, Any],
    lus: list[tuple[Board, bool]],
    memoire: dict[str, Any],
    *,
    memoire_suivi: dict[str, Any] | None = None,
    executer: Executer | None = None,
) -> Passage:
    """Un passage : la relance, ou l'alerte, de chaque carte refusée d'un board de production."""
    passe = _Passe(reglages, memoire, memoire_suivi, executer)
    for board, campagne in lus:
        if not campagne:
            passe.passer(board)
    jeu = passe.jeu
    return Passage(tuple(jeu.actes), tuple(jeu.alertes), passe.memoire_neuve())
