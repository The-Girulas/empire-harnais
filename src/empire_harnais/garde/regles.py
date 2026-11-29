"""Les règles du garde : `verifier(action) -> Verdict`.

Refusé : toute écriture dans un profil en service, dans la configuration racine, dans les
services de démarrage ou la crontab, hors autorisation en cours de validité (EX-034) ;
toute commande d'écriture à cible implicite (EX-269) ; toute carte d'un board de
production assignée à un profil d'essai ou garé (Q48) ; par la porte d'assignation, toute
carte d'un appelant hors service vers un profil en service (J2, M1). Lecture permise partout.
"""

from __future__ import annotations

import datetime as dt
import shlex
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from empire_harnais.garde import autorisations as auto
from empire_harnais.garde import hermes_vocabulaire as vocab
from empire_harnais.garde import zones
from empire_harnais.garde.reglages import (
    Reglages,
    absolu,
    construire,
    normaliser_profil,
)
from empire_harnais.garde.zones import Atteinte

GENRES = (
    "ecriture",  # un fichier ou un dossier (chemin absolu)
    "profil",  # une commande Hermes qui écrit dans un profil
    "config_racine",  # une commande qui écrit ~/.hermes/config.yaml
    "service",  # launchctl, gateway install... : services de démarrage
    "crontab",  # la commande crontab
    "carte",  # une carte assignée (board, assigne)
    "board",  # une écriture sur un board nommé, sans assignation
    "triage_modele",  # kanban specify|decompose : appel de modèle, assignés choisis par lui
    "gestion_board",  # kanban boards rm|remove|delete|rename <slug>
    "cible_implicite",  # une écriture sans profil ou board nommé
    "illisible",  # une commande que le garde ne sait pas lire
    "mention",  # une commande inconnue qui mentionne une zone protégée sans chemin lisible
)

_MESSAGES = {
    "profil_en_service": "Écriture refusée dans un profil en service ({cible}, {chemin}).",
    "config_racine": "Écriture refusée dans la configuration racine de Hermes ({chemin}).",
    "services_demarrage": "Écriture refusée dans les services de démarrage ({chemin}).",
    "crontab": "Écriture refusée dans la crontab ({chemin}).",
    "autorisations": "Écriture refusée dans le dossier des autorisations ({chemin}) : "
    "une autorisation se dépose hors de l'agent gardé.",
    "ancetre_protege": "Écriture refusée sur {chemin}, qui contient une zone protégée ({cible}).",
}
_SUITE = " Il faut une relève ou une fiche C2 en cours de validité."
# Le début du `detail` d'une action tirée d'une commande que le garde ne sait pas lire
# (bash_outils.inconnue) : le refus dit alors quoi faire pour une lecture (W4).
PREFIXE_INCONNUE = "commande non reconnue"
CONSEIL_LECTURE = (
    " Le garde ne sait pas si cette commande lit ou écrit. Pour lire : cat, grep, head, tail, "
    "stat, diff, cmp, awk sans redirection ni system, ou l'outil de lecture."
)


@dataclass(frozen=True)
class Action:
    genre: str
    chemin: str | None = None
    profil: str | None = None
    board: str | None = None
    assigne: str | None = None
    detail: str = ""
    # Les mots de la commande simple qui écrit (après sudo, env, rtk...) ; None pour une
    # redirection, un Write ou un Edit. Une autorisation qui nomme sa commande ne couvre
    # qu'une action dont les mots commencent par ceux de cette commande.
    argv: tuple[str, ...] | None = None


@dataclass(frozen=True)
class Motif:
    code: str
    cible: str
    message: str
    chemin: str | None = None


@dataclass(frozen=True)
class Verdict:
    accepte: bool
    motifs: tuple[Motif, ...] = ()
    autorisations: tuple[str, ...] = field(default=())

    def lignes(self) -> list[str]:
        return [m.message for m in self.motifs]

    def en_dict(self) -> dict[str, Any]:
        return {
            "accepte": self.accepte,
            "motifs": [asdict(m) for m in self.motifs],
            "autorisations": list(self.autorisations),
        }


def verifier(
    action: Action | Iterable[Action],
    reglages: dict[str, Any] | Reglages | None = None,
    maintenant: dt.datetime | None = None,
) -> Verdict:
    """Juge une action (ou une suite d'actions) ; un seul motif suffit à refuser le tout."""
    reg = reglages if isinstance(reglages, Reglages) else construire(reglages)
    actions = [action] if isinstance(action, Action) else list(action)
    moment = maintenant or dt.datetime.now().astimezone()
    autos, _rejets = auto.charger(reg.dossier_autorisations)
    motifs: list[Motif] = []
    fiches: list[str] = []
    for a in actions:
        if a.genre not in GENRES:
            raise ValueError(f"genre d'action inconnu : {a.genre!r}")
        motifs += _motifs_directs(a, reg)
        for atteinte in _atteintes(a, reg):
            levee, echue = auto.chercher(atteinte, autos, moment, a.argv)
            if levee:
                fiches.append(levee.fiche)
            else:
                motif = _motif(atteinte, a.detail, echue)
                borne = auto.bornee(atteinte, autos, moment)
                if borne:
                    seules = " ; ".join(shlex.join(c) for c in borne.commandes)
                    texte = (
                        f" L'autorisation « {borne.fiche} » ne couvre que : {seules}."
                    )
                    motif = replace(motif, message=motif.message + texte)
                motifs.append(motif)
    motifs = list(dict.fromkeys(motifs))
    return Verdict(not motifs, tuple(motifs), tuple(dict.fromkeys(fiches)))


def verifier_carte(
    board: str | None,
    assigne: str | None,
    reglages: dict[str, Any] | Reglages | None = None,
    *,
    appelant: object = None,
) -> Verdict:
    """Pour le plugin `empire` (vague 2) : une carte de ce board peut-elle aller à ce profil ?

    Sans `appelant` (le garde, ses tests, l'observateur), le verdict de Q48 seul. Avec lui (la
    porte d'assignation, J2 M1, B1-4) : refusée aussi, sur tout board, une carte d'un appelant
    hors de `garde.profils_en_service` vers un profil qui y est. Un appelant qui n'est pas un
    nom (`APPELANT_ILLISIBLE`, un texte vide, un non-texte) compte hors de la liste."""
    reg = reglages if isinstance(reglages, Reglages) else construire(reglages)
    verdict = verifier(Action("carte", board=board, assigne=assigne), reg)
    if appelant is None:
        return verdict
    motifs = (*verdict.motifs, *_motifs_essai_vers_service(assigne, appelant, reg))
    motifs = tuple(dict.fromkeys(motifs))
    return Verdict(not motifs, motifs, verdict.autorisations)


# J2, M1 : la garde des cartes d'essai. L'appelant illisible se passe ainsi, jamais par None,
# qui veut dire « aucun appelant » (le verdict de Q48 seul).
APPELANT_ILLISIBLE = ""
CODE_ESSAI_VERS_SERVICE = "carte_essai_vers_service"


def _motifs_essai_vers_service(
    assigne: str | None, appelant: object, reg: Reglages
) -> list[Motif]:
    """Le motif de M1 : le profil visé est en service et l'appelant ne l'est pas, ou est
    illisible. Les noms se comparent par `normaliser_profil`, comme le garde."""
    if not assigne or not zones.est_en_service(assigne, reg):
        return []
    vise = normaliser_profil(assigne)
    lu = appelant.strip() if isinstance(appelant, str) else ""
    if lu and zones.est_en_service(lu, reg):
        return []
    if lu:
        qui = f"le profil appelant « {lu} » n'est pas dans garde.profils_en_service"
    else:
        qui = "profil appelant illisible, compté hors de garde.profils_en_service"
    return [
        Motif(
            CODE_ESSAI_VERS_SERVICE,
            f"{vocab.nom(lu)}:{vocab.nom(vise)}",
            f"Carte refusée : {qui}, et « {vise} » y est ; une carte d'essai ne va "
            "jamais à un profil en service (B1-4).",
        )
    ]


def _atteintes(a: Action, reg: Reglages) -> list[Atteinte]:
    if a.genre == "ecriture" and a.chemin:
        return zones.classer_chemin(absolu(a.chemin), reg)
    if a.genre == "profil" and a.profil and zones.est_en_service(a.profil, reg):
        nom = normaliser_profil(a.profil)
        return [
            Atteinte(
                "profil_en_service", f"profil:{nom}", zones.dossier_profil(nom, reg)
            )
        ]
    if a.genre == "config_racine":
        return [Atteinte("config_racine", "config_racine", reg.config_racine)]
    if a.genre == "service":
        return [Atteinte("services_demarrage", "services_demarrage", None)]
    if a.genre == "crontab":
        return [Atteinte("crontab", "crontab", None)]
    return []


def _motifs_directs(a: Action, reg: Reglages) -> list[Motif]:
    """Les motifs qu'aucune autorisation ne lève."""
    if a.genre == "carte":
        return _motifs_carte(a.board, a.assigne, reg)
    if a.genre in _MOTIFS_BOARD:
        return _motifs_board(a, reg)
    if a.genre == "cible_implicite":
        return [
            Motif(
                "cible_implicite",
                a.detail or "hermes",
                f"Cible implicite refusée ({a.detail}) : nommer le profil (hermes -p <nom>) "
                "ou le board (hermes kanban --board <slug>).",
            )
        ]
    if a.genre == "illisible":
        return [
            Motif(
                "illisible",
                "commande",
                f"Commande illisible qui touche une zone protégée ({a.detail}).",
            )
        ]
    if a.genre == "mention":
        return [
            Motif(
                "mention",
                a.detail,
                f"Commande non reconnue qui nomme une zone protégée ({a.detail})."
                + CONSEIL_LECTURE
                + " Pour écrire : le chemin en clair, par une commande connue.",
            )
        ]
    return []


_MOTIFS_BOARD = {
    "triage_modele": (
        "board_production_modele",
        "Refusé : sur le board de production « {b} », `kanban specify|decompose` appelle "
        "un modèle (appel payant), et `decompose` lui fait choisir les assignés ; le faire "
        "sur le board de la campagne.",
    ),
    "gestion_board": (
        "board_production_gestion",
        "Refusé : `kanban boards rm|rename` vise le board de production « {b} ».",
    ),
}


def _motifs_board(a: Action, reg: Reglages) -> list[Motif]:
    """Un board de production ne se décompose, ne se retire ni ne se renomme (reprise A4)."""
    # Le slug, lu comme Hermes (kanban_db.py:376-386).
    b = str(a.board or "").strip().lower()
    if b not in reg.boards_production:
        return []
    code, texte = _MOTIFS_BOARD[a.genre]
    return [Motif(code, f"board:{b}", texte.format(b=b))]


def _motifs_carte(board: str | None, assigne: str | None, reg: Reglages) -> list[Motif]:
    if board is None or not str(board).strip():
        return [
            Motif(
                "cible_implicite",
                "board",
                "Carte refusée : board implicite (le board courant peut être la production) ; "
                "nommer le board (--board <slug>).",
            )
        ]
    b = str(board).strip().lower()
    if (
        b not in reg.boards_production
        or not assigne
        or str(assigne).strip().lower() == "none"
    ):
        return []
    nom = normaliser_profil(assigne)
    motifs = []
    if zones.est_essai(nom, reg):
        motifs.append(
            Motif(
                "carte_profil_essai",
                f"{b}:{vocab.nom(nom)}",
                f"Carte refusée : le board « {b} » est en production et « {nom} » est un profil d'essai (Q48).",
            )
        )
    if zones.est_gare(nom, reg):
        motifs.append(
            Motif(
                "carte_profil_gare",
                f"{b}:{vocab.nom(nom)}",
                f"Carte refusée : le board « {b} » est en production et « {nom} » est garé "
                f"(marqueur {zones.MARQUEUR_GARE}) ; le dispatcher la réclamerait (Q48).",
            )
        )
    return motifs


def _motif(atteinte: Atteinte, detail: str, echue: auto.Autorisation | None) -> Motif:
    chemin = atteinte.chemin or detail or atteinte.cible
    texte = _MESSAGES[atteinte.code].format(cible=atteinte.cible, chemin=chemin)
    if atteinte.code not in auto.NON_LEVABLES:
        texte += _SUITE
    if detail and detail != chemin:
        texte += f" Commande : {detail}."
    if detail.startswith(PREFIXE_INCONNUE):
        texte += CONSEIL_LECTURE
    if echue:
        texte = (
            f"Autorisation échue (fiche « {echue.fiche} », échéance {echue.echeance.isoformat()}). "
            + texte
        )
        return Motif("autorisation_echue", atteinte.cible, texte, atteinte.chemin)
    return Motif(atteinte.code, atteinte.cible, texte, atteinte.chemin)
