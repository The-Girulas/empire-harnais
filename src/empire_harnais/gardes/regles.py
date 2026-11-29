"""Les huit gardes, une fonction chacune : elles rendent un `Refus` ou None.

Chaque garde ne juge que ses outils et rend vite. Les noms de profils, d'états, d'outils, de
natures et de statuts viennent tous des réglages de l'appel (V22-14).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from empire_harnais.patron.passation import EnteteInvalide, entete_de_carte

from . import chemins, intention
from .appel import Appel, Panne, champ


@dataclass(frozen=True)
class Refus:
    """Le refus d'une garde : son texte, s'il est de panne, la carte concernée."""

    texte: str
    panne: bool = False
    carte: str | None = None


FINS = ("kanban_complete", "kanban_request_review")


def fin_sans_action(a: Appel, actions: Any) -> Refus | None:
    if a.outil not in FINS:
        return None
    worker = a.worker()
    if not worker or a.carte_visee() != worker or actions(worker) > 0:
        return None
    return Refus(
        f"aucune action n'est comptée pour la carte {worker} : une clôture sans action "
        "est refusée. Agissez (lire, écrire, lancer une commande), puis clôturez.",
        carte=worker,
    )


def _rouverte(carte: str, etat: Any) -> Refus:
    return Refus(
        f"la carte {carte} est {etat} : on ne la modifie ni ne la rouvre. La suite est une "
        "carte fille : kanban_create avec cette carte en parent.",
        carte=carte,
    )


def _etat_fini(a: Appel, ident: str) -> Any:
    """L'état de la carte `ident` s'il est dans `carte_finie.etats`, sinon None."""
    carte = a.carte(ident)
    etat = None if carte is None else champ(carte, "status")
    return (
        etat
        if isinstance(etat, str) and etat in a.cfg["carte_finie"]["etats"]
        else None
    )


def _finie_terminal(a: Appel) -> Refus | None:
    commandes = a.commandes_kanban()
    if commandes is None:
        return (
            Refus(
                "la ligne de commande ne se découpe pas et vise le Kanban : refusée dans le doute."
            )
            if a.illisible_et_kanban()
            else None
        )
    verbes = a.cfg["carte_finie"]["verbes"]
    for c in commandes:
        if c.verbe not in verbes:
            continue
        cibles = c.positionnels()
        cibles = cibles[1:2] if c.verbe == "link" else cibles[:64]
        for ident in cibles:
            etat = _etat_fini(a, ident)
            if etat is not None:
                return _rouverte(ident, etat)
    return None


def carte_finie(a: Appel) -> Refus | None:
    if a.outil == "terminal":
        return _finie_terminal(a)
    if a.outil not in a.cfg["carte_finie"]["outils"]:
        return None
    ident = a.carte_visee()
    etat = _etat_fini(a, ident) if ident else None
    return None if etat is None else _rouverte(ident or "", etat)


def revue_sans_controleur(a: Appel) -> Refus | None:
    commandes = a.commandes_kanban() or []
    revues = [c for c in commandes if c.verbe == "request-review"]
    if a.outil != "kanban_request_review" and not revues:
        return None
    if a.cause:
        raise Panne(a.cause)
    controleur = a.profil_de("controleur")
    texte = (
        f"la revue se demande au profil {controleur} : reviewer doit valoir exactement "
        f"{controleur}."
    )
    if a.outil == "kanban_request_review":
        reviewer = a.args.get("reviewer")
        ok = isinstance(reviewer, str) and reviewer.strip() == controleur
        return None if ok else Refus(texte)
    for c in revues:
        valeur = c.option("reviewer")
        if valeur is None or valeur.strip() != controleur:
            return Refus(texte)
    return None


def blocage_sans_nature(a: Appel) -> Refus | None:
    commandes = a.commandes_kanban() or []
    blocs = [c for c in commandes if c.verbe == "block"]
    if a.outil != "kanban_block" and not blocs:
        return None
    natures = a.cfg["blocage"]["natures"]
    texte = f"un blocage porte sa nature : kind parmi {', '.join(natures)}."
    if a.outil == "kanban_block":
        kind = a.args.get("kind")
        return None if isinstance(kind, str) and kind in natures else Refus(texte)
    for c in blocs:
        if c.option("kind") not in natures:
            return Refus(texte)
    return None


def _entete_de(a: Appel, worker: str) -> Any:
    """L'en-tête de la carte du worker : None hors patron ou carte inconnue ; EnteteInvalide."""
    carte = a.carte(worker)
    if carte is None:
        return None
    corps = champ(carte, "body")
    return entete_de_carte(corps if isinstance(corps, str) else "")


def ecriture_avant_p5(a: Appel) -> Refus | None:
    if a.outil not in ("write_file", "patch"):
        return None
    derniere = a.cfg["avant_p5"]["derniere_etape"]
    worker = a.worker()
    if derniere == 0 or not worker:
        return None
    try:
        entete = _entete_de(a, worker)
    except EnteteInvalide as e:
        return Refus(
            f"l'en-tête patron de la carte ne se lit pas ({e}) : écriture refusée avant P5.",
            carte=worker,
        )
    if entete is None or entete.etape > derniere:
        return None
    texte = (
        f"la carte est à l'étape {entete.etape}, avant P5 (l'étape {derniere} close) : "
        "écrire hors de l'espace de travail de la carte est refusé."
    )
    espace = a.env("HERMES_KANBAN_WORKSPACE")
    if not espace or not espace.startswith("/"):
        return Refus(
            texte + " L'espace de la carte est absent ou relatif.", carte=worker
        )
    ancre = a.env("TERMINAL_CWD")
    for chemin in chemins.chemins_ecrits(a.outil, a.args):
        if not chemins.sous_l_espace(chemin, espace, ancre):
            return Refus(texte, carte=worker)
    return None


def skill_manage(a: Appel) -> Refus | None:
    if a.outil != "skill_manage":
        return None
    if a.cause:
        raise Panne(a.cause)
    permis = a.cfg["skill_manage"]["permis"]
    if permis is None:
        permis = [a.profil_de("orchestrateur"), a.profil_de("controleur")]
    if a.nom_du_profil() in permis:
        return None
    return Refus(
        "skill_manage est réservé aux profils : "
        + ", ".join(permis)
        + ". Le profil de l'appel n'en est pas, ou reste inconnu."
    )


def _egal(a: Any, b: Any) -> bool:
    return isinstance(a, bool) is isinstance(b, bool) and a == b


def statut_hors_enumeration(a: Appel) -> Refus | None:
    if a.cause or a.outil is None:
        return None
    for regle in a.cfg["enumerations"]:
        if regle["outil"] != a.outil:
            continue
        if not all(
            k in a.args and _egal(a.args[k], v)
            for k, v in regle.get("quand", {}).items()
        ):
            continue
        valeur = a.args.get(regle["champ"])
        if valeur is None or (isinstance(valeur, str) and valeur in regle["valeurs"]):
            continue
        return Refus(
            f"{regle['champ']} doit valoir l'une de : {', '.join(regle['valeurs'])}."
        )
    return None


def carte_sans_intention(a: Appel) -> Refus | None:
    if a.outil != "kanban_create":
        return None
    corps = a.args.get("body")
    if not isinstance(corps, str):
        return None
    try:
        entete = entete_de_carte(corps)
    except EnteteInvalide as e:
        return Refus(f"l'en-tête patron de la carte neuve ne se lit pas ({e}).")
    noms = a.cfg["carte_neuve"]["intention"]
    if entete is None or not noms:
        return None
    absents = intention.manques(corps, noms)
    if not absents:
        return None
    return Refus(
        "il manque à la carte neuve, hors de l'en-tête : " + ", ".join(absents) + "."
    )
