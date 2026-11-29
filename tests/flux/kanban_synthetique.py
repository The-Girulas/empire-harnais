"""Un Kanban synthétique au schéma de Hermes v0.22.5, partagé par les essais du flux."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

# Colonnes utilisées, telles que dans hermes_cli/kanban_db.py:776-781 (tasks),
# 893-900 (task_events) et 909-917 (task_runs).
SCHEMA_KANBAN = """
CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL,
                    created_at INTEGER NOT NULL);
CREATE TABLE task_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, profile TEXT,
                        status TEXT NOT NULL, started_at INTEGER NOT NULL, ended_at INTEGER);
CREATE TABLE task_events (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, run_id INTEGER,
                          kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL);
"""
T0 = 1793170000  # 2026-10-28, en secondes


def base_synthetique(chemin: Path) -> None:
    """Une carte qui naît, voit sa prise refusée (parent pas fini : ready -> todo,
    hermes_cli/kanban_db.py:2183-2191), redevient prête, est prise, bat, puis se termine ;
    une autre est bloquée."""
    con = sqlite3.connect(chemin)
    con.executescript(SCHEMA_KANBAN)
    con.execute(
        "INSERT INTO tasks VALUES ('t_a1', 'titre secret', 'juriste', 'done', ?)", (T0,)
    )
    con.execute(
        "INSERT INTO tasks VALUES ('t_b2', 'autre', 'chasseur', 'blocked', ?)", (T0,)
    )
    con.execute(
        "INSERT INTO task_runs VALUES (1, 't_a1', 'juriste', 'done', ?, ?)",
        (T0 + 10, T0 + 70),
    )
    evenements = [
        ("t_a1", None, "created", {"assignee": "juriste", "status": "ready"}, T0),
        ("t_a1", None, "claim_rejected", {"reason": "parents_not_done"}, T0 + 5),
        ("t_a1", None, "promoted", None, T0 + 8),
        ("t_a1", 1, "claimed", {"lock": "x", "expires": 1, "run_id": 1}, T0 + 10),
        ("t_a1", 1, "spawned", {"pid": 42}, T0 + 11),
        ("t_a1", 1, "heartbeat", {"note": "CONTENU-NOTE"}, T0 + 40),
        (
            "t_a1",
            1,
            "completed",
            {"result_len": 9, "summary": "CONTENU-RESUME"},
            T0 + 70,
        ),
        ("t_b2", None, "created", {"assignee": "chasseur"}, T0 + 80),
        (
            "t_b2",
            None,
            "blocked",
            {"reason": "CONTENU-RAISON", "kind": "needs_input"},
            T0 + 90,
        ),
        ("t_b2", None, "sorte_future", None, T0 + 95),
    ]
    con.executemany(
        "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?, ?, ?, ?, ?)",
        [(t, r, k, json.dumps(p) if p else None, c) for t, r, k, p, c in evenements],
    )
    con.commit()
    con.close()
