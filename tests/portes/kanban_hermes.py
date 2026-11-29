"""Un Tableau au schéma de Hermes v0.22.5, écrit comme Hermes l'écrit, pour les essais des portes.

Colonnes reprises de `hermes_cli/kanban_db.py:775-917` (SCHEMA_SQL : tasks, task_comments,
task_events, task_runs), réduites à celles que lisent les portes. Les écritures suivent le
code installé :
- un commentaire : une ligne `task_comments` et un événement `commented` `{author, len}`
  (`add_comment`, kanban_db.py:1670-1685) ;
- une revue demandée : `review_requested` `{summary, implementer, reviewer}` (3369-3378) ;
- des changements demandés : `changes_requested` `{reason, implementer, reviewer, status}`
  (3459-3469).
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT,
                    status TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE task_comments (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                            author TEXT NOT NULL, body TEXT NOT NULL, created_at INTEGER NOT NULL);
CREATE TABLE task_events (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                          run_id INTEGER, kind TEXT NOT NULL, payload TEXT,
                          created_at INTEGER NOT NULL);
CREATE TABLE task_runs (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL,
                        profile TEXT, status TEXT NOT NULL, started_at INTEGER NOT NULL,
                        ended_at INTEGER, outcome TEXT);
"""


def creer_base(chemin: Path) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(chemin)
    con.executescript(SCHEMA)
    con.commit()
    con.close()
    return chemin


def carte(
    chemin: Path,
    tid: str,
    corps: str,
    assigne: str = "redacteur-essai",
    statut: str = "running",
    cree_le: int | None = None,
) -> str:
    con = sqlite3.connect(chemin)
    con.execute(
        "INSERT INTO tasks (id, title, body, assignee, status, created_at) VALUES (?,?,?,?,?,?)",
        (tid, "titre", corps, assigne, statut, cree_le or int(time.time())),
    )
    con.commit()
    con.close()
    return tid


def evenement(chemin: Path, tid: str, sorte: str, charge: dict | None = None) -> None:
    con = sqlite3.connect(chemin)
    con.execute(
        "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?,?,?,?,?)",
        (tid, None, sorte, json.dumps(charge) if charge else None, int(time.time())),
    )
    con.commit()
    con.close()


def commenter(chemin: Path, tid: str, auteur: str, texte: str) -> int:
    """Comme `add_comment` (kanban_db.py:1670-1685)."""
    con = sqlite3.connect(chemin)
    cur = con.execute(
        "INSERT INTO task_comments (task_id, author, body, created_at) VALUES (?,?,?,?)",
        (tid, auteur.strip(), texte.strip(), int(time.time())),
    )
    con.execute(
        "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?,?,?,?,?)",
        (
            tid,
            None,
            "commented",
            json.dumps({"author": auteur, "len": len(texte)}),
            int(time.time()),
        ),
    )
    con.commit()
    con.close()
    return int(cur.lastrowid or 0)


def commentaires(chemin: Path, tid: str) -> list[tuple[str, str]]:
    con = sqlite3.connect(chemin)
    lignes = con.execute(
        "SELECT author, body FROM task_comments WHERE task_id = ? ORDER BY id", (tid,)
    ).fetchall()
    con.close()
    return [(a, b) for a, b in lignes]
