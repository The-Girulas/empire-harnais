"""La porte de clôture (R02) : `kanban_complete` et `kanban_request_review` d'une carte du patron.

L'étape et la sortie de la carte se lisent par l'API du patron (INTERFACES § 7) :
`entete_de_carte(corps)` dit si la carte est au patron (None : hors patron, elle passe toujours),
`verifier_passation(corps, arguments, reglages)` rend ce qui manque à la sortie nommée dans les
arguments de clôture (`metadata.patron.sortie`, sinon le premier `.md` de `artifacts`). La porte
de l'étape vient du contrat (`patron.contrats.etape(n)["porte"]`) ; quand elle existe, le tour
réel s'y ajoute (`portes.tour`). Un chemin relatif de sortie part du dossier de la séance.

J2 (A6) : une sortie « impossible, voici pourquoi » ne paie pas le tour ; le gardien de la porte
juge `kanban_complete` (`portes.gardiens`) ; les critères gelés gardent leur empreinte
(`portes.gel`).

Fin (paquet L2, R79 et R81) : en dernier, `portes.longcours.juger_cloture` exige un socle vert
au-delà de `long_cours.socle_niveau_min` et, au plafond du budget de la carte, un rapport
partiel aux lacunes marquées ; au plus un refus de porte `socle` et un de porte `budget`.

HQ-1 (R28) : une sortie sous l'espace de travail jetable géré de la carte doit figurer dans
`artifacts` (l'argument ou `metadata.artifacts`, que Hermes fusionne, tools/kanban_tools.py:
383-395). Hermes efface cet espace à la clôture, avant le crochet, et n'en garde que les fichiers
déclarés dans `artifacts` (hermes_cli/kanban_db.py:2739-2742, 2917-2995) ; il refuse lui-même la
clôture si la copie échoue (`ArtifactPreservationError`, :2960-2970). Un espace `dir` ou
`worktree` n'est pas jugé ici.

HQ-11 : de même pour chaque fichier que la sortie cite (`patron.jointes`, relevé pendant le
contrôle de la sortie) sous cet espace. Hermes copie les fichiers joints à plat, sous leur seul
nom, ou `<nom>_<n><suffixe>` quand il est pris (:3035-3044) : un fichier à joindre (la sortie et
ses fichiers cités sous l'espace) dont le nom se confond avec celui d'un autre fichier déclaré ou à
joindre est refusé, car sa copie ne se distinguerait plus après la clôture.

HQ-2, HQ-12 (bloquant du Contrôleur neuf) : la porte juge le chemin que l'observateur relit. Après
la clôture, l'observateur relit la sortie et chaque fichier cité tels qu'ils sont écrits ; un
chemin qui passe par l'espace effacé ne mène plus qu'à sa copie jointe. « Sous l'espace » se juge
donc aussi sur le chemin écrit, étape par étape : un chemin qui passe par l'espace (« .. », un lien
posé dans l'espace) vers un fichier hors de lui est refusé, et le refus nomme le chemin écrit et
le chemin réel par lequel le citer.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from empire_harnais import chemins, config
from empire_harnais.patron import contrats, jointes
from empire_harnais.patron.passation import (
    EnteteInvalide,
    chemin_sortie,
    entete_de_carte,
    sortie_impossible,
    verifier_passation,
)

from . import gardiens, gel, longcours, tour
from .appel import Appel
from .carte import Carte, lire_carte
from .espace import espace_jetable_gere
from .refus import Refus
from .reglages import delai_ms


def _absolu(appel: Appel, valeur: Any) -> Any:
    if isinstance(valeur, str) and valeur.strip():
        return str(appel.chemin(valeur.strip()))
    return valeur


def arguments_absolus(appel: Appel) -> dict[str, Any]:
    """Une copie des arguments où la sortie et les artefacts sont des chemins absolus."""
    args = dict(appel.args)
    meta = args.get("metadata")
    if isinstance(meta, dict):
        meta = dict(meta)
        patron = meta.get("patron")
        if isinstance(patron, dict) and "sortie" in patron:
            meta["patron"] = {**patron, "sortie": _absolu(appel, patron["sortie"])}
        if isinstance(meta.get("artifacts"), list):
            meta["artifacts"] = [_absolu(appel, a) for a in meta["artifacts"]]
        args["metadata"] = meta
    if isinstance(args.get("artifacts"), list):
        args["artifacts"] = [_absolu(appel, a) for a in args["artifacts"]]
    return args


def _artefacts(arguments: dict[str, Any]) -> list[str]:
    """Les chemins déclarés : l'argument `artifacts` et `metadata.artifacts`."""
    meta = arguments.get("metadata")
    meta = meta if isinstance(meta, dict) else {}
    return [
        a
        for liste in (arguments.get("artifacts"), meta.get("artifacts"))
        if isinstance(liste, list)
        for a in liste
        if isinstance(a, str) and a.strip()
    ]


def _racines_kanban(appel: Appel) -> list[str]:
    """Où Hermes range les espaces jetables : `HERMES_KANBAN_HOME` s'il est posé, sinon la racine
    de Hermes (`kanban_home`, hermes_cli/kanban_db.py:400-408), ici `chemins.hermes`."""
    hermes = config.valeur(
        appel.reglages or {}, "chemins.hermes", config.du_socle("chemins.hermes")
    )
    racines = [os.path.expanduser(str(hermes))]
    maison = (appel.environ.get("HERMES_KANBAN_HOME") or "").strip()
    return [os.path.expanduser(maison), *racines] if maison else racines


def _espace_jetable(appel: Appel, carte: Carte) -> str | None:
    """L'espace de travail jetable géré de la carte, ou None (un espace d'un autre genre, ou
    hors des racines où Hermes range les siens)."""
    if carte.espace_genre != "scratch" or not carte.espace_chemin:
        return None
    espace = os.path.expanduser(carte.espace_chemin)
    if not espace_jetable_gere(espace, _racines_kanban(appel), appel.environ):
        return None
    return espace


def _joint(chemin: str, artefacts: list[str]) -> bool:
    return any(chemins.meme(a, chemin, si_doute=False) for a in artefacts)


def sortie_non_jointe(
    appel: Appel, carte: Carte, arguments: dict[str, Any]
) -> list[str]:
    """HQ-1 : la sortie nommée sous l'espace jetable géré de la carte sans figurer dans
    `artifacts` ; le manque nomme `artifacts` et le chemin."""
    sortie = chemin_sortie(arguments)
    if sortie is None:
        return []
    espace = _espace_jetable(appel, carte)
    if espace is None or not chemins.sous(sortie, espace, si_doute=True):
        return []
    if _joint(sortie, _artefacts(arguments)):
        return []
    return [
        f"sortie non jointe : {sortie} est dans l'espace de travail jetable de la carte, "
        "que Hermes efface à la clôture ; la déclarer aussi dans artifacts, au même chemin "
        "que metadata.patron.sortie"
    ]


def cites_non_joints(
    appel: Appel, carte: Carte, arguments: dict[str, Any], cites: list[Path]
) -> list[str]:
    """HQ-11 : un fichier cité sous l'espace jetable géré de la carte sans figurer dans
    `artifacts`, ou un fichier à joindre (la sortie et ses fichiers cités sous cet espace) dont
    le nom se confond avec celui d'un autre fichier déclaré ou à joindre ; chaque manque nomme
    `artifacts` et le chemin."""
    espace = _espace_jetable(appel, carte)
    if espace is None:
        return []
    artefacts = _artefacts(arguments)
    sous = [
        str(c) for c in dict.fromkeys(cites) if chemins.sous(c, espace, si_doute=True)
    ]
    manques = [
        f"fichier cité non joint : {c} est dans l'espace de travail jetable de la carte, que "
        "Hermes efface à la clôture ; le déclarer aussi dans artifacts"
        for c in sous
        if not _joint(c, artefacts)
    ]
    sortie = chemin_sortie(arguments)
    if sortie is not None and chemins.sous(sortie, espace, si_doute=True):
        sous = [sortie, *sous]
    return manques + _noms_confondus(sous, artefacts)


def _noms_confondus(a_joindre: list[str], artefacts: list[str]) -> list[str]:
    """Pour chaque fichier à joindre, un autre fichier, déclaré ou à joindre, dont la copie à
    plat passerait pour la sienne, ou l'inverse (`jointes.se_confond`) : un manque par paire."""
    tous = list(dict.fromkeys([*a_joindre, *artefacts]))
    manques: list[str] = []
    signales: set[str] = set()
    for f in dict.fromkeys(a_joindre):
        if f in signales:
            continue
        autres = [
            a
            for a in tous
            if a != f
            and (jointes.se_confond(f, a) or jointes.se_confond(a, f))
            and not chemins.meme(a, f, si_doute=False)
        ]
        if autres:
            signales.update(autres)
            manques.append(
                f"fichiers à joindre de même nom : {f} et {autres[0]} ; Hermes copie les "
                "fichiers d'artifacts à plat dans les pièces jointes de la carte, sous leur "
                "seul nom (<nom>_<n><suffixe> quand il est pris), et leurs copies ne se "
                "distingueraient plus : renommer l'un d'eux"
            )
    return manques


def _passe_par(chemin: str, espace: str) -> bool:
    """Le chemin, tel qu'il est écrit, passe-t-il par l'espace ? Chaque étape de sa lecture (un
    préfixe écrit, liens et `..` suivis comme le noyau les lit) est jugée ; une seule dans
    l'espace suffit : après l'effacement, la lecture s'y arrête."""
    parties = Path(chemin).parts
    return any(
        chemins.sous(Path(*parties[:i]), espace, si_doute=True)
        for i in range(1, len(parties) + 1)
    )


def lus_au_travers(
    appel: Appel, carte: Carte, arguments: dict[str, Any], cites: list[Path]
) -> list[str]:
    """HQ-2, HQ-12 : la sortie ou un fichier cité dont le chemin écrit passe par l'espace jetable
    géré de la carte vers un fichier hors de cet espace ; le manque nomme le chemin écrit et le
    chemin réel. Les chemins qui mènent sous l'espace relèvent de HQ-1 et HQ-11."""
    espace = _espace_jetable(appel, carte)
    if espace is None:
        return []
    sortie = chemin_sortie(arguments)
    lus = dict.fromkeys([*([sortie] if sortie else []), *(str(c) for c in cites)])
    return [
        f"chemin lu au travers de l'espace jetable : {c} passe par l'espace de travail "
        "jetable de la carte, que Hermes efface à la clôture, vers un fichier hors de cet "
        "espace ; après la clôture, ce chemin ne mène plus nulle part : le citer par son "
        f"chemin réel, {os.path.realpath(c)}"
        for c in lus
        if not chemins.sous(c, espace, si_doute=True) and _passe_par(c, espace)
    ]


def juger(appel: Appel) -> list[Refus]:
    """Le refus de la clôture, ou rien si la carte est hors patron, inconnue, ou si tout y est."""
    tid = appel.carte_visee
    if tid is None:
        return []  # Hermes exige task_id hors worker (tools/kanban_tools.py:209-228)
    db = appel.hermes.chemin_db(appel.board_arg)
    carte = lire_carte(db, tid, delai_ms(appel.reglages))
    if carte is None:
        return []
    commun = {"carte": tid, "board": appel.board_lu(), "board_arg": appel.board_arg}
    try:
        entete = entete_de_carte(carte.corps)
    except EnteteInvalide as e:
        return [Refus("patron", (str(e),), **commun)]
    if entete is None:
        return []
    arguments = arguments_absolus(appel)
    with jointes.releves() as cites:
        manques = verifier_passation(carte.corps, arguments, appel.reglages)
    manques = manques + sortie_non_jointe(appel, carte, arguments)
    manques = manques + cites_non_joints(appel, carte, arguments, cites)
    manques = manques + lus_au_travers(appel, carte, arguments, cites)
    porte = (contrats.etape(entete.etape) or {}).get("porte")
    # Une sortie « impossible, voici pourquoi » ne paie pas le tour (A6-5).
    if porte and not sortie_impossible(arguments):
        manques = manques + tour.manques(appel.reglages, carte, porte, arguments)
    refus = (
        [Refus(porte or "patron", tuple(manques), etape=entete.etape, **commun)]
        if manques
        else []
    )
    refus += gardiens.juger(appel, porte, commun, entete.etape)
    refus += gel.juger_cloture(entete, commun)
    # Fin, paquet L2 (R79, R81) : le socle vert et le budget de la carte, en dernier, pour que
    # le message des portes d'avant garde son rang.
    return refus + longcours.juger_cloture(
        outil=appel.outil,
        carte=tid,
        corps=carte.corps,
        niveau=entete.niveau,
        arguments=arguments,
        reglages=reglages_du_budget(appel.reglages),
        commun=commun,
        etape=entete.etape,
    )


# Les défauts de `budget.*` déclarés (L2-10 : `budget.avertissement` 0,9 ; `budget.campagne`
# nul, aucun plafond de campagne ; le schéma les porte en `default`). La porte du long cours les
# lit par `evaluateur.budget`, qui lève sur une clé absente : sans eux, des réglages sans
# section `budget` fermeraient toute clôture d'une carte du patron, en panne.
BUDGET_PAR_DEFAUT = {
    "avertissement": 0.9,
    "au_plafond": "rapport_partiel",
    "campagne": None,
    "facteur_exception": 2.0,
}


def reglages_du_budget(reglages: dict[str, Any]) -> dict[str, Any]:
    """Les réglages, une clé de `budget.*` absente prise à `BUDGET_PAR_DEFAUT` ; la valeur de
    l'utilisateur gagne, une valeur refusée reste refusée par `evaluateur.budget`."""
    return config.fusionner({"budget": BUDGET_PAR_DEFAUT}, reglages)
