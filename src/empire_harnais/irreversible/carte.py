"""Le go par carte `needs_input` (EX-107) : la porte nominative du Monarque, sur le Tableau.

Le protocole, natif de Hermes v0.22.5 :
1. avant l'acte, le worker bloque sa carte par `kanban_block` avec `kind="needs_input"` et une
   raison qui porte le marqueur `[go:<classe>]` puis décrit l'acte (tools/kanban_tools_schemas.py:
   170-202). Un blocage `needs_input` va au Monarque : c'est le seul genre qui porte une
   décision (gateway/kanban_watchers_notifier.py:438-442) ;
2. le Monarque répond en débloquant la carte (`hermes kanban unblock`, Desktop) : l'événement
   `unblocked` suit le `blocked` (hermes_cli/kanban_db.py:3560-3600) ;
3. le worker reprend et agit : le go vaut pour cette classe, sur cette carte, tant qu'elle n'est
   pas rebloquée, mise en attente (`scheduled`, W3b) ni close, et au plus
   `irreversible.validite_go` après le déblocage.
Une carte ne demande le go qu'une fois : un second blocage du même genre après un déblocage
part en triage (BLOCK_RECURRENCE_LIMIT = 2, kanban_db.py:114, 3238-3245). Un second acte
irréversible demande donc sa propre carte (« chaque irréversible a sa carte », R64).

Lu dans `task_events` (kanban_db.py:893-900), base ouverte en lecture seule (`mode=ro`) ; seuls
`kind` et la présence du marqueur dans `reason` sont lus, rien n'en est recopié.
"""

from __future__ import annotations

import json
import os
import sqlite3
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux.kanban import boards_trouves, chemin_board
from empire_harnais.flux.reglages import dossier_hermes
from empire_harnais.flux.sessions import ouvrir_lecture_seule

SORTES = (
    "blocked",
    "unblocked",
    "block_loop_detected",
    "completed",
    "dependency_wait",
    "archived",
    # W3b : une mise en attente (kanban_db.py:3868-3894) clôt la demande et le go déjà donné ;
    # l'`unblocked` qui la lève (3589) n'est pas la réponse du Monarque à la demande.
    "scheduled",
)
REQUETE = (
    "SELECT kind, payload, created_at FROM task_events WHERE task_id = ? "
    f"AND kind IN ({', '.join('?' * len(SORTES))}) ORDER BY id"
)


def marqueur(reglages: dict[str, Any], classe: str) -> str:
    gabarit = str(config.valeur(reglages, "irreversible.marqueur_go", "[go:{classe}]"))
    return gabarit.replace("{classe}", classe)


def base_du_worker(reglages: dict[str, Any], environ: Mapping[str, str]) -> Path | None:
    """La base du Tableau d'un worker : HERMES_KANBAN_DB, que le répartiteur pose
    (hermes_cli/kanban_db_dispatch.py:2848), sinon celle de son board."""
    epinglee = (environ.get("HERMES_KANBAN_DB") or "").strip()
    if epinglee:
        return Path(epinglee)
    racine = (environ.get("HERMES_KANBAN_HOME") or "").strip()
    racine_p = Path(os.path.expanduser(racine)) if racine else dossier_hermes(reglages)
    return chemin_board(
        racine_p, (environ.get("HERMES_KANBAN_BOARD") or "default").strip()
    )


def evenements(base: Path, carte: str, delai_ms: int) -> list[tuple[str, dict, int]]:
    """(sorte, charge, date) des événements utiles de la carte ; lève sqlite3.Error si illisible."""
    if not base.is_file():
        raise sqlite3.OperationalError(f"Tableau absent : {base}")
    con = ouvrir_lecture_seule(base, delai_ms)
    try:
        lignes = con.execute(REQUETE, (carte, *SORTES)).fetchall()
    finally:
        con.close()
    sortie = []
    for sorte, brute, date in lignes:
        try:
            charge = json.loads(brute) if brute else {}
        except ValueError:
            charge = {}
        sortie.append(
            (str(sorte), charge if isinstance(charge, dict) else {}, int(date or 0))
        )
    return sortie


def _demande(charge: dict, marque: str) -> bool:
    if charge.get("kind") != "needs_input":
        return False
    raison = charge.get("reason")
    return isinstance(raison, str) and marque in raison


def go_accorde(
    evts: list[tuple[str, dict, int]],
    marque: str,
    maintenant: int,
    validite_s: int | None,
) -> bool:
    """Vrai si la dernière demande de go (marque) a été débloquée et que rien ne l'a close depuis."""
    etat, moment = None, 0
    for sorte, charge, date in evts:
        if sorte == "blocked":
            etat = "demande" if _demande(charge, marque) else None
        elif sorte == "unblocked":
            etat, moment = ("accorde", date) if etat == "demande" else (None, 0)
        else:  # triage, clôture, attente, archivage : la demande ne vaut plus
            etat = None
    if etat != "accorde":
        return False
    return validite_s is None or maintenant - moment <= validite_s


def bases_pour_carte(
    reglages: dict[str, Any], environ: Mapping[str, str]
) -> list[Path]:
    """Où chercher une carte nommée par un agent : sa base épinglée, sinon chaque board."""
    epinglee = (environ.get("HERMES_KANBAN_DB") or "").strip()
    if epinglee:
        return [Path(epinglee)]
    return [chemin for _, chemin in boards_trouves(reglages)]
