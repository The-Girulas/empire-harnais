"""Aucun agent ne lève un blocage qui attend le Monarque (R64, W3 ; EX-107).

Le manque du verdict de J1 : un orchestrateur hors worker qui débloquait au terminal sa propre
carte `needs_input` fabriquait le go du Monarque (carte.py : le go est un `unblocked` après la
demande). Seul le Monarque lève une telle carte, depuis le Desktop ou son shell, où aucun crochet
d'agent ne tourne ; un agent ne le fait qu'avec une autorisation du garde en cours de validité,
`irreversible:deblocage` (toute carte) ou `irreversible:deblocage:<carte>`, déposée hors des
agents (autorisations.py).

Une carte attend le Monarque quand elle est `blocked` ou `scheduled` (les statuts que lève
`unblock_task`, hermes_cli/kanban_db.py:3589) et qu'un blocage d'un genre réservé n'a été suivi
d'aucune levée : `needs_input` toujours (aucun agent ne lève un `needs_input`, sans exception),
plus `irreversible.genres_du_monarque`, dont `porte_initiale` pour une carte née bloquée sans
type (la porte du Monarque d'un playbook, playbooks/instancier.py). Le détail et ses preuves sont
dans attente.py.

Les voies qui la lèvent, dans Hermes v0.22.5, et ce que le crochet en voit :
- l'outil `kanban_unblock` (tools/kanban_tools.py:1260-1271) : sa carte, `task_id` ;
- la mise en attente, qui garde le `block_kind` (kanban_db.py:3868-3894), suivie d'un déblocage
  qui lève `scheduled` (3589) : refusée par l'outil `kanban_schedule` (tools/kanban_tools.py:
  852-870 : sa carte, `task_id`, sinon celle du worker, 189-228), le verbe `schedule`, la
  fonction `schedule_task` et HTTP (statut `scheduled`, plugin_api.py:598). Voie relevée par le
  second Contrôleur de W3, reprise en W3b ;
- le terminal, le code et un shell ouvert (`irreversible.lanceurs`) : `hermes kanban unblock`,
  `promote` et `schedule` (hermes_cli/kanban.py:1009-1032, 1091-1101 ; kanban_db.py:3485-3525,
  3560-3600), les fonctions `unblock_task`, `promote_task`, `schedule_task`, une écriture SQL sur
  kanban.db, et HTTP vers les routes des cartes du Tableau, montées sous /api/plugins/kanban
  (hermes_cli/web_server_dashboard.py:1185-1187) : PATCH /tasks/<id> (statut ready :
  unblock_task ; scheduled : schedule_task ; todo, triage : écriture directe ;
  plugins/kanban/dashboard/plugin_api.py:578-603, 692-716, 742-799) et POST /tasks/bulk (858-879).
Le texte de ces outils est lu, jamais ce que la commande fera ; il est lu comme le shell et le
serveur le liront (lecture.py : guillemets, antislashs, continuations, %XX, segments `.` et
`..`), et pour process_manage avec le texte en attente de sa séance (saisie.py). Chaque carte
qu'il nomme en clair est relue au Tableau (lecture seule). Sont refusées par prudence : une voie
sans aucune carte connue nommée en clair (une variable, une boucle, un UPDATE sans id), une voie
dont le texte porte une substitution ou une indirection (même à côté d'une carte connue), et un
verbe de `hermes kanban` que le shell bâtit. Une mention de la racine du Tableau avec une méthode
d'écriture est une voie HTTP, même sans `tasks` en clair.

Limite écrite : la lecture du texte aura toujours une forme qui lui échappe. Un texte encodé
(base64, chr, un fichier ou un script qu'on lance), ou un `kanban.db` nommé autrement (un joker,
un lien), ne nomme aucune voie : il passe. Une barrière qui ne dépend pas de la voie est
impossible dans Hermes v0.22.5, et voici pourquoi :
- l'événement `unblocked` ne porte aucun auteur : `(task_id, run_id, kind, payload, created_at)`
  (hermes_cli/kanban_db.py:1845-1853), payload `status`/`resume_status` ou rien (3593-3600) ; le
  refus de `hermes kanban unblock` ne tient qu'à `HERMES_KANBAN_TASK` (hermes_cli/kanban.py:
  1020-1022), une variable que l'agent retire ; l'auteur n'est noté qu'avec `--reason` (1026-1027) ;
- le terminal d'un agent lance `bash -c` sous le même utilisateur que la dorsale du Desktop et le
  shell du Monarque (tools/environments/local.py:1106-1113, aucun changement d'utilisateur), et
  `~/.hermes/kanban.db` est à lui (-rw-r--r-- amadeus) : tout processus d'agent l'écrit ;
- une fenêtre d'appel d'outil (pre_tool_call, post_tool_call) ne borne pas l'acte :
  `terminal(background=true)` rend la main avant que la commande ne tourne (tools/terminal_tool.py:
  1590-1593), et `bash` lance en session neuve (local.py:1112) ; un `nohup`, un `sleep` puis
  l'acte tombent hors de toute fenêtre. Et une fenêtre ouverte par n'importe quel agent de la
  passerelle partagée refuserait à tort un vrai go du Monarque tombé pendant elle, sans qu'il
  puisse se redemander sur la même carte (BLOCK_RECURRENCE_LIMIT, kanban_db.py:114, 3238-3245).
La barrière qui tient est celle de l'utilisateur : le go par autorisation du garde, déposée par
un autre utilisateur (autorisations.py, `autorisation_hors_agents`). Un go par carte reste
forgeable par un agent qui encode sa commande ; le choix revient au pilote.
"""

from __future__ import annotations

import datetime as dt
import re
import sqlite3
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from empire_harnais import config
from empire_harnais.irreversible import autorisations, lecture, saisie
from empire_harnais.irreversible.attente import (  # noqa: F401  (API du module, W3)
    GENRES_DEFAUT,
    PORTE_INITIALE,
    TOUJOURS,
    etat,
    genres,
)
from empire_harnais.irreversible.sources import textes

OUTIL = "kanban_unblock"  # tools/kanban_tools.py:1260
MISE_EN_ATTENTE = "kanban_schedule"  # tools/kanban_tools.py:852
OUTILS = frozenset({OUTIL, MISE_EN_ATTENTE})
VERBES = frozenset(
    {"unblock", "promote", "schedule"}
)  # hermes_cli/kanban_parser.py:326-334
FONCTIONS = frozenset(
    {"unblock_task", "promote_task", "schedule_task", *OUTILS}
)  # kanban_db.py:3481, 3560, 3868
BASES = ("kanban.db", "hermes_kanban_db")  # kanban_db.py:538-565 (HERMES_KANBAN_DB)
ORDRES_SQL = frozenset({"update", "insert", "replace", "delete"})
CLASSE = "deblocage"
# Un identifiant possible : Hermes nomme ses cartes t_<8 hexadécimaux> (kanban_db.py:990), mais
# le Tableau est relu pour chaque mot, sans supposer de forme. Tous sont relus, par lots.
CANDIDAT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_-]{2,63}")

MSG_REFUS = (
    "Déblocage refusé : la carte {cartes} attend le Monarque. Aucun agent ne la lève ni ne la "
    "met en attente (schedule), ni par kanban_unblock ou kanban_schedule, ni au terminal, ni par "
    "le code, ni par HTTP : le Monarque la débloque lui-même, depuis le Desktop ou son shell, ou "
    "dépose une autorisation du garde (cible irreversible:deblocage). Ne contourne pas ce refus."
)
MSG_DOUTE = (
    "Déblocage refusé par prudence : {outil} vise le Tableau ({voies}) sans nommer en clair "
    "une carte connue ; le crochet ne peut pas vérifier qu'aucune n'attend le Monarque. Nomme "
    "chaque carte en clair. Ne contourne pas ce refus."
)
MSG_INDIRECTION = (
    "Déblocage refusé par prudence : {outil} vise le Tableau ({voies}) et porte une substitution "
    "ou une indirection ($, accent grave, accolades, joker, redirection d'entrée, eval, xargs, un "
    "interpréteur, un verbe bâti) ; le crochet ne peut pas savoir quelle carte elle nommera. "
    "Nomme chaque carte en clair, sans indirection, ou passe par kanban_unblock. Ne contourne "
    "pas ce refus."
)
MSG_ILLISIBLE = (
    "Déblocage refusé par prudence : le Tableau n'a pas pu être vérifié ({erreur})."
)
MSG_ECARTEE = (
    "Une autorisation couvre ce déblocage, mais son fichier vient de l'utilisateur des agents "
    "ou se laisse modifier par lui : elle ne vaut que déposée par un autre utilisateur. "
)


@dataclass(frozen=True)
class Visee:
    """Ce qu'un appel vise : ses voies vers le Tableau, et les cartes possibles qu'il nomme."""

    voies: tuple[str, ...]
    candidats: tuple[str, ...]
    exige_carte: bool  # une voie de lanceur : sans carte connue nommée, le doute refuse
    indirecte: bool = (
        False  # une substitution, une indirection ou un verbe bâti : le doute refuse
    )


@dataclass(frozen=True)
class Jugement:
    permis: bool
    message: str = ""
    preuve: str = (
        ""  # la fiche d'autorisation : pour la ligne de commande, jamais au flux
    )


# ---------------------------------------------------------------- ce que vise l'appel


def voies(texte: str) -> list[str]:
    """Les voies vers le Tableau que ce texte nomme (commande, code, http, base), lu comme le
    shell et le serveur le liront (lecture.py)."""
    lu = lecture.comme_le_shell(texte)
    bas = lu.lower()
    mots = set(re.findall(r"[a-z0-9_]+", bas))
    trouvees = []
    if ("kanban" in mots and mots & VERBES) or lecture.verbe_bati(lu):
        trouvees.append("commande")
    if mots & FONCTIONS:
        trouvees.append("code")
    if lecture.vise_les_cartes(lu):
        trouvees.append("http")
    if any(b in bas for b in BASES) and mots & ORDRES_SQL:
        trouvees.append("base")
    return trouvees


def _candidats(texte: str) -> set[str]:
    """Les cartes possibles d'un texte : tel qu'écrit, lu comme le shell, lu comme le serveur."""
    lu = lecture.comme_le_shell(texte)
    formes = (texte, lu, lecture.comme_le_serveur(lu))
    return {c for forme in formes for c in CANDIDAT.findall(forme)}


def _indirect(texte: str) -> bool:
    lu = lecture.comme_le_shell(texte)
    return lecture.indirection(lu) or lecture.verbe_bati(lu)


def _carte_de_l_outil(
    outil: str, args: dict[str, Any], environ: Mapping[str, str]
) -> str | None:
    """La carte d'un outil du Tableau : `task_id`, sinon, pour kanban_schedule, celle du worker
    (_default_task_id et _require_task_id, tools/kanban_tools.py:189-228 : HERMES_KANBAN_TASK,
    pour un worker du répartiteur ; ici lue dans tous les cas, par prudence). kanban_unblock
    exige task_id (1260-1271)."""
    nom = args.get("task_id")
    if isinstance(nom, str) and nom.strip():
        return nom.strip()
    if outil == MISE_EN_ATTENTE:
        return (environ.get("HERMES_KANBAN_TASK") or "").strip() or None
    return None


def viser(
    outil: str,
    args: dict[str, Any],
    lanceurs: Iterable[str],
    environ: Mapping[str, str] | None = None,
) -> Visee | None:
    """La visée d'un appel qui peut lever un blocage ou mettre en attente une carte qui attend
    le Monarque, ou None. Pour process_manage, le texte en attente de sa séance est lu avec le
    morceau neuf (saisie.py)."""
    if outil in OUTILS:
        nom = _carte_de_l_outil(outil, args, environ or {})
        return Visee(("outil",), (nom,), exige_carte=False) if nom else None
    if outil not in set(lanceurs):
        return None
    morceaux = list(textes(args))
    attente = saisie.texte_juge(outil, args)
    if attente is not None:
        morceaux.append(attente)
    trouvees = sorted({v for t in morceaux for v in voies(t)})
    if not trouvees:
        return None
    candidats = set().union(*(_candidats(t) for t in morceaux))
    indirecte = any(_indirect(t) for t in morceaux)
    return Visee(tuple(trouvees), tuple(sorted(candidats)), True, indirecte)


# ---------------------------------------------------------------- le jugement


def _autorisation(
    attendues: list[str], reglages: dict, maintenant: dt.datetime, uid: int | None
) -> tuple[str | None, bool]:
    """(fiche qui couvre le déblocage, une autorisation a-t-elle été écartée)."""
    generale = autorisations.chercher(CLASSE, reglages, maintenant, uid)
    if generale.fiche:
        return generale.fiche, False
    ecartee, fiches = generale.ecartee, []
    for ident in attendues:
        une = autorisations.chercher(f"{CLASSE}:{ident}", reglages, maintenant, uid)
        ecartee = ecartee or une.ecartee
        if not une.fiche:
            return None, ecartee
        fiches.append(une.fiche)
    return (", ".join(sorted(set(fiches))) or None), ecartee


def juger(
    outil: str,
    args: dict[str, Any],
    *,
    reglages: dict[str, Any],
    environ: Mapping[str, str],
    maintenant: dt.datetime,
    uid_agents: int | None = None,
) -> Jugement | None:
    """None si l'appel ne lève aucun blocage du Monarque ; sinon le refus, ou le permis d'une
    autorisation du garde. Un morceau de process_manage permis entre au texte en attente de sa
    séance (saisie.py)."""
    lanceurs = config.valeur(reglages, "irreversible.lanceurs", []) or []
    jugement = _juger(outil, args, lanceurs, reglages, environ, maintenant, uid_agents)
    if (jugement is None or jugement.permis) and outil in set(lanceurs):
        saisie.retenir(outil, args)
    return jugement


def _juger(
    outil: str,
    args: dict[str, Any],
    lanceurs: Iterable[str],
    reglages: dict[str, Any],
    environ: Mapping[str, str],
    maintenant: dt.datetime,
    uid_agents: int | None,
) -> Jugement | None:
    visee = viser(outil, args, lanceurs, environ)
    if visee is None:
        return None
    try:
        attendues, connues = etat(reglages, environ, visee.candidats)
    except (sqlite3.Error, OSError) as exc:
        return Jugement(False, MSG_ILLISIBLE.format(erreur=type(exc).__name__))
    douteuse = visee.exige_carte and (visee.indirecte or not connues)
    if not attendues and not douteuse:
        return None
    fiche, ecartee = _autorisation(attendues, reglages, maintenant, uid_agents)
    if fiche:
        return Jugement(True, preuve=fiche)
    prefixe = MSG_ECARTEE if ecartee else ""
    if attendues:
        return Jugement(False, prefixe + MSG_REFUS.format(cartes=", ".join(attendues)))
    gabarit = MSG_INDIRECTION if visee.indirecte else MSG_DOUTE
    voies_lues = ", ".join(visee.voies)
    return Jugement(False, prefixe + gabarit.format(outil=outil, voies=voies_lues))
