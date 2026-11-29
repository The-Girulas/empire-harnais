"""Un Tableau synthétique au schéma de Hermes v0.22.5, pour le go par carte `needs_input`.

Colonnes de hermes_cli/kanban_db.py:776-781 et 864-870 (tasks, dont `block_kind`) et 893-900
(task_events). Les charges des événements ont la forme de `_route_block` (kanban_db.py:3240-3244 :
reason, kind, recurrences, source_status), de `unblock_task` (kanban_db.py:3593-3600 : rien, ou
status et resume_status) et du blocage à la création (kanban_db.py:1304-1310 : reason
« initial_status », sans kind). L'état de la carte suit ses événements comme chez Hermes : un
`blocked` la pose `blocked` avec son `block_kind` (gardé au déblocage, kanban_db.py:3578-3582),
un `unblocked` la remet `ready`. L'essai avec le vrai code de Hermes est dans test_hermes_reel.py.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL,
                    created_at INTEGER NOT NULL, block_kind TEXT);
CREATE TABLE task_events (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, run_id INTEGER,
                          kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL);
"""


def bloque(raison: str, sorte: str = "needs_input") -> tuple[str, dict]:
    return "blocked", {
        "reason": raison,
        "kind": sorte,
        "recurrences": 1,
        "source_status": "running",
    }


def bloque_a_la_creation() -> tuple[str, dict]:
    """La carte née bloquée d'un playbook (`--initial-status blocked`), sans type."""
    return "blocked", {
        "reason": "initial_status",
        "status": "blocked",
        "actor": "default",
    }


def debloque() -> tuple[str, None]:
    return "unblocked", None


def programme(raison: str | None = None) -> tuple[str, dict]:
    """La mise en attente (`schedule_task`, kanban_db.py:3868-3894) : statut `scheduled`,
    événement `scheduled` de charge {reason} ; le `block_kind` reste (3876-3884 ne le touche pas)."""
    return "scheduled", {"reason": raison}


def classe_sur_place(sorte: str) -> tuple[str, dict]:
    """Un blocage sans type classé sur place (block_task, kanban_db.py:3157-3171) : le
    `block_kind` change, le statut reste `blocked`."""
    return "blocked", {"kind": sorte, "reason": None, "classified_in_place": True}


def _etat(evenements: list[tuple[str, str | None]]) -> tuple[str, str | None]:
    """(status, block_kind) après ces événements, comme block_task, schedule_task et
    unblock_task les écrivent (block_kind survit au déblocage, kanban_db.py:3581-3585)."""
    statut, genre = "running", None
    for sorte, brute in evenements:
        charge = json.loads(brute) if brute else {}
        if sorte == "blocked":
            statut, genre = "blocked", charge.get("kind") or genre
        elif sorte == "scheduled":
            statut = "scheduled"
        elif sorte in ("unblocked", "promoted_manual"):
            statut = "ready"
        elif sorte in ("completed", "archived"):
            statut = "done" if sorte == "completed" else "archived"
    return statut, genre


def tableau(
    chemin: Path, carte: str, evenements: list[tuple[str, dict | None, int]]
) -> Path:
    """Une carte et ses événements (sorte, charge, date en secondes)."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    neuve = not chemin.exists()
    con = sqlite3.connect(chemin)
    if neuve:
        con.executescript(SCHEMA)
    con.executemany(
        "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?, NULL, ?, ?, ?)",
        [
            (carte, sorte, json.dumps(charge) if charge else None, t)
            for sorte, charge, t in evenements
        ],
    )
    tous = con.execute(
        "SELECT kind, payload FROM task_events WHERE task_id = ? ORDER BY id", (carte,)
    ).fetchall()
    statut, genre = _etat(tous)
    con.execute(
        "INSERT OR REPLACE INTO tasks VALUES (?, 'envoyer le dossier', 'chasseur', ?, ?, ?)",
        (carte, statut, evenements[0][2] if evenements else 0, genre),
    )
    con.commit()
    con.close()
    return chemin
