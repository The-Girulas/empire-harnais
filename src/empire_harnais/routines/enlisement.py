"""L'enlisement qui agit : redirection, arrêt, relève, reconception, garde-fous natifs.

Chaque acte a une clé stable (clé d'idempotence de `create`) ; la mémoire retient les actes faits.
"""

from __future__ import annotations

import copy
import json
import subprocess
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from types import SimpleNamespace
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.config import Erreur, ReglagesInvalides
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import IDENTIFIANT
from empire_harnais.flux.kanban import chemin_board
from empire_harnais.flux.sessions import ouvrir_lecture_seule
from empire_harnais.releve.cles_hermes import poussees

from . import reglages as R
from .tableau import Board

SOURCE = "empire_enlisement"
SORTES = ("redirection", "arret", "releve", "reconception")
ECHEC = "acte_echoue"
CLE_AGIR = "enlisement.agir"
CLE_DELAI = "enlisement.delai_commande_s"
AGIR_DEFAUT = True
DELAI_DEFAUT = 120
ACTIVES = ("running", "ready")
FERMEES = ("done", "archived")
CLE_GARDE = "hermes.tool_loop_guardrails.hard_stop_enabled"
CLE_STALL = "hermes.agent.stall_guards"

Executer = Callable[[list[str]], tuple[int, str]]


@dataclass(frozen=True)
class Acte:
    sorte: str
    board: str
    carte: str
    lieu: str
    cle: str
    commandes: tuple[tuple[str, ...], ...]
    fait: bool
    carte_neuve: str | None = None


@dataclass(frozen=True)
class Passage:
    actes: tuple[Acte, ...]
    alertes: tuple[dict, ...]
    memoire: dict


@dataclass(frozen=True)
class _Prevu:
    sorte: str
    cible: str
    cle: str
    commandes: tuple[tuple[str, ...], ...]
    niveau: str
    texte: str
    cree: bool = False


def _refuser(cle: str, valeur: Any, attendu: str):
    raise ReglagesInvalides([Erreur(cle, valeur, attendu)])


def _agir_reglage(reglages: dict[str, Any]) -> bool:
    valeur = config.valeur(reglages, CLE_AGIR, AGIR_DEFAUT)
    if not isinstance(valeur, bool):
        _refuser(CLE_AGIR, valeur, "true ou false")
    return valeur


def _delai(reglages: dict[str, Any]) -> int:
    valeur = config.valeur(reglages, CLE_DELAI, DELAI_DEFAUT)
    if isinstance(valeur, bool) or not isinstance(valeur, int) or valeur < 1:
        _refuser(CLE_DELAI, valeur, "un entier, au moins 1")
    return valeur


def _lancer(argv: list[str], delai: int) -> tuple[int, str]:
    """L'exécutant par défaut : un délai dépassé ou un binaire absent est un échec."""
    try:
        fini = subprocess.run(
            argv, capture_output=True, text=True, timeout=delai, check=False
        )
    except (subprocess.TimeoutExpired, OSError):
        return 1, ""
    return fini.returncode, fini.stdout or ""


def _assignes(reglages: dict[str, Any], board: str) -> dict[str, str | None]:
    chemin = chemin_board(rg.dossier_hermes(reglages), board)
    if not chemin.is_file():
        return {}
    attente = rg.attente_verrou_ms(reglages)
    with closing(ouvrir_lecture_seule(chemin, attente)) as con:
        return {str(i): a for i, a in con.execute("SELECT id, assignee FROM tasks")}


def _identifiant_neuf(sortie: str) -> str | None:
    """L'`id` que rend `create --json`, ou rien si la sortie n'en porte pas."""
    try:
        ident = json.loads(sortie).get("id")
    except (ValueError, AttributeError):
        return None
    return ident if isinstance(ident, str) and IDENTIFIANT.fullmatch(ident) else None


class _Passe:
    def __init__(self, reglages, refus, memoire, executer):
        self.reglages, self.refus = reglages, refus
        self.seuils = R.enlisement(reglages)
        self.agit = _agir_reglage(reglages)
        delai = _delai(reglages)
        self.executer = executer or (lambda argv: _lancer(argv, delai))
        orch = str(config.valeur(reglages, "profils.orchestrateur"))
        hermes = list(config.valeur(reglages, "commandes.hermes"))
        self.prefixe = [*hermes, "-p", orch, "kanban", "--board"]
        self.memoire = copy.deepcopy(memoire or {})
        lire = self.memoire.get
        self.faits, self.blancs = set(lire("faits", [])), set(lire("a_blanc", []))
        self.echecs, self.releves = set(lire("echecs", [])), dict(lire("releves", {}))
        self.actes: list[Acte] = []
        self.alertes: list[dict] = []
        self.tentees: set[str] = set()

    def memoire_neuve(self) -> dict:
        return self.memoire | {
            "faits": sorted(self.faits),
            "a_blanc": sorted(self.blancs),
            "echecs": sorted(self.echecs),
            "releves": self.releves,
        }

    def passer(self, board: Board) -> None:
        voir = _Board(self, board)
        for carte in list(board.cartes.values()):
            if carte.statut in FERMEES:
                continue
            for prevu in voir.prevoir(carte):
                self._jouer(board.nom, voir.lieu(carte.ident), prevu)

    def a_faire(self, cle: str) -> bool:
        if cle in self.faits or cle in self.tentees:
            return False
        return self.agit or cle not in self.blancs

    def _jouer(self, board: str, lieu: str, prevu: _Prevu) -> None:
        self.tentees.add(prevu.cle)
        alerte = {"niveau": prevu.niveau, "source": SOURCE, "carte": prevu.cible}
        alerte |= {"board": board, "sorte": prevu.sorte}
        base = (prevu.sorte, board, prevu.cible, lieu, prevu.cle, prevu.commandes)
        if not self.agit:
            self.blancs.add(prevu.cle)
            self.actes.append(Acte(*base, False))
            self.alertes.append(alerte | {"texte": "À blanc : " + prevu.texte})
            return
        neuve, code = self._enchainer(prevu)
        if code != 0 or (prevu.cree and neuve is None):
            self.actes.append(Acte(*base, False))
            if prevu.cle not in self.echecs:
                self.echecs.add(prevu.cle)
                texte = f"Acte d'enlisement échoué : {prevu.texte[:60]}, code {code}."
                alerte |= {"niveau": "N2", "sorte": ECHEC, "texte": texte}
                self.alertes.append(alerte)
            return
        self.faits.add(prevu.cle)
        if prevu.sorte == "releve" and neuve:
            self.releves[f"{board}:{neuve}"] = lieu
        texte = prevu.texte + (f", carte {neuve}" if neuve else "")
        self.actes.append(Acte(*base, True, neuve))
        self.alertes.append(alerte | {"texte": texte + "."})

    def _enchainer(self, prevu: _Prevu) -> tuple[str | None, int]:
        neuve = None
        for commande in prevu.commandes:
            code, sortie = self.executer(list(commande))
            if code != 0:
                return None, code
            if commande[len(self.prefixe) + 1] == "create":
                neuve = _identifiant_neuf(sortie)
                if neuve is None:
                    return None, 0
        return neuve, 0


class _Board:
    def __init__(self, passe: _Passe, board: Board):
        self.p, self.b = passe, board
        self.bloquees: set[str] = set()
        self._assignes: dict[str, str | None] | None = None

    def lieu(self, carte: str) -> str:
        return self.p.releves.get(f"{self.b.nom}:{carte}", carte)

    def _chaine(self, lieu: str) -> list[str]:
        debut = self.b.nom + ":"
        suite = [
            k[len(debut) :]
            for k, v in self.p.releves.items()
            if v == lieu and k.startswith(debut)
        ]
        return [lieu, *suite]

    def _commande(self, verbe: str, *reste: str) -> tuple[str, ...]:
        return (*self.p.prefixe, self.b.nom, verbe, *reste)

    def _bloquer(self, carte: str) -> list[tuple[str, ...]]:
        lue = self.b.cartes.get(carte)
        if lue is None or lue.statut not in ACTIVES or carte in self.bloquees:
            return []
        self.bloquees.add(carte)
        return [
            self._commande(
                "block", carte, f"Arrêt de l'Empire : enlisement de {carte}."
            )
        ]

    def _creer(
        self, titre: str, corps: str, cle: str, assigne: str | None
    ) -> tuple[str, ...]:
        qui = ["--assignee", assigne] if assigne else ["--triage"]
        return self._commande(
            "create", titre, "--body", corps, *qui, "--idempotency-key", cle, "--json"
        )

    def _assigne(self, carte: str) -> str | None:
        if self._assignes is None:
            self._assignes = _assignes(self.p.reglages, self.b.nom)
        return self._assignes.get(carte)

    def prevoir(self, carte) -> list[_Prevu]:
        c, s, n = carte.ident, self.p.seuils, self.b.comptes
        lieu = self.lieu(c)
        lieux = self._chaine(lieu)
        suite, total = self.p.refus.get(c, (0, 0))
        e = SimpleNamespace(
            carte=carte, c=c, lieu=lieu, lieux=lieux, suite=suite, total=total
        )
        e.blocages, e.ratees = n[(c, "blocked")], n[(c, "changes_requested")]
        e.cumul = sum(n[(x, "changes_requested")] for x in lieux)
        arret = (
            e.blocages > s["repetitions"]
            or e.suite >= s["refus_consecutifs"]
            or e.total >= s["refus_total"]
        )
        faire = []
        if arret:
            faire.append(self._arret)
        elif e.blocages >= s["repetitions"]:
            faire.append(self._redirection)
        if e.cumul >= s["reconception"]:
            faire.append(self._reconception)
        elif e.ratees >= s["echecs"]:
            faire.append(self._releve)
        return [x for x in (f(e) for f in faire) if x is not None]

    def _cle(self, sorte: str, cible: str) -> str | None:
        cle = f"enlisement-{sorte}:{self.b.nom}:{cible}"
        return cle if self.p.a_faire(cle) else None

    def _arret(self, e: SimpleNamespace) -> _Prevu | None:
        if (cle := self._cle("arret", e.c)) is None:
            return None
        commandes = self._bloquer(e.c)
        etat = (
            "bloquée par l'Empire"
            if commandes
            else f"déjà à l'arrêt ({e.carte.statut})"
        )
        texte = f"Arrêt : la carte {e.c} ({self.b.nom}) {etat}, {e.blocages} blocages, {e.suite} refus de suite, {e.total} au total"
        return _Prevu("arret", e.c, cle, tuple(commandes), "N2", texte)

    def _redirection(self, e: SimpleNamespace) -> _Prevu | None:
        if (cle := self._cle("redirection", e.c)) is None:
            return None
        consigne = f"Redirection de l'Empire : {e.blocages} blocages ; change d'approche avant tout nouvel essai."
        texte = f"Redirection : la carte {e.c} ({self.b.nom}), {e.blocages} blocages, consigne déposée"
        commande = self._commande("comment", e.c, consigne)
        return _Prevu("redirection", e.c, cle, (commande,), "N3", texte)

    def _reconception(self, e: SimpleNamespace) -> _Prevu | None:
        if (cle := self._cle("reconception", e.lieu)) is None:
            return None
        corps = (
            f"But : remettre en cause la conception du lieu {e.lieu} (board {self.b.nom}).\n"
            f"État : {e.cumul} corrections ratées au même endroit, cartes {', '.join(e.lieux)}.\n"
            "Consigne : ne relance pas d'exécutant ; revois la demande et le découpage."
        )
        commandes = [self._creer(f"Reconception de {e.lieu}", corps, cle, None)]
        for x in e.lieux:
            commandes += self._bloquer(x)
        texte = f"Reconception : le lieu {e.lieu} ({self.b.nom}), {e.cumul} corrections ratées au même endroit"
        return _Prevu("reconception", e.lieu, cle, tuple(commandes), "N2", texte, True)

    def _releve(self, e: SimpleNamespace) -> _Prevu | None:
        if (cle := self._cle("releve", e.c)) is None:
            return None
        corps = (
            f"But : reprendre le travail de la carte {e.c} (board {self.b.nom}, lieu {e.lieu}) par un exécutant neuf.\n"
            f"État : {e.ratees} corrections ratées, {e.blocages} blocages ; le fil de {e.c} garde les demandes.\n"
            f"Consigne : lis le fil de {e.c} ; ne refais pas l'approche qui a échoué ; choisis-en une autre."
        )
        commandes = [self._creer(f"Relève de {e.c}", corps, cle, self._assigne(e.c))]
        commandes += self._bloquer(e.c)
        texte = f"Relève : la carte {e.c} ({self.b.nom}), {e.ratees} corrections ratées, passe à un exécutant neuf"
        return _Prevu("releve", e.c, cle, tuple(commandes), "N3", texte, True)


def agir(
    reglages: dict[str, Any],
    lus: list[tuple[Board, bool]],
    refus: dict[str, tuple[int, int]],
    memoire: dict[str, Any],
    executer: Executer | None = None,
) -> Passage:
    """Un passage : décide et joue les actes de chaque board de production lu."""
    passe = _Passe(reglages, refus, memoire, executer)
    for board, campagne in lus:
        if not campagne:
            passe.passer(board)
    return Passage(tuple(passe.actes), tuple(passe.alertes), passe.memoire_neuve())


def garde_fous(reglages: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Les feuilles de garde-fou que la relève pousse, profil exécutant par profil."""
    for cle in (CLE_GARDE, CLE_STALL):
        valeur = config.valeur(reglages, cle, None)
        if not isinstance(valeur, bool):
            _refuser(cle, valeur, "true ou false : déclaré pour les profils exécutants")
    generaux = config.valeur(reglages, "generaux", None) or {}
    rendu = {}
    for profil in generaux:
        pousses = poussees(reglages, str(profil))
        rendu[str(profil)] = {
            cle: valeur
            for cle, (valeur, _source) in pousses.items()
            if cle.startswith("tool_loop_guardrails.") or cle == "agent.stall_guards"
        }
    return rendu


_ABSENTE = object()


def _lire(arbre: Any, cle: str) -> Any:
    noeud = arbre
    for part in cle.split("."):
        if not isinstance(noeud, dict) or part not in noeud:
            return _ABSENTE
        noeud = noeud[part]
    return noeud


def ecarts_garde_fous(
    reglages: dict[str, Any], profil: str, config_profil: dict[str, Any]
) -> list[str]:
    """Une ligne par feuille absente ou d'une autre valeur ; la clé, jamais la valeur."""
    attendues = garde_fous(reglages)
    if profil not in attendues:
        raise ValueError(f"{profil} : pas un profil exécutant (generaux)")
    ecarts = []
    for cle, voulue in sorted(attendues[profil].items()):
        lue = _lire(config_profil or {}, cle)
        if lue is _ABSENTE:
            ecarts.append(f"{cle} : absente du config.yaml de {profil}")
        elif lue != voulue or type(lue) is not type(voulue):
            ecarts.append(f"{cle} : autre valeur que celle d'empire.yaml ({profil})")
    return ecarts


def verifier_profils(reglages: dict[str, Any]) -> dict[str, list[str]]:
    racine = Path(rg.dossier_hermes(reglages))
    rendu = {}
    for profil in garde_fous(reglages):
        fichier = racine / "profiles" / profil / "config.yaml"
        if not fichier.is_file():
            rendu[profil] = [f"config.yaml absent pour {profil}"]
            continue
        lu = yaml.safe_load(fichier.read_text(encoding="utf-8")) or {}
        rendu[profil] = ecarts_garde_fous(reglages, profil, lu)
    return rendu
