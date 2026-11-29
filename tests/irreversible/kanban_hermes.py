"""Un Tableau à la forme de celui de Hermes v0.22.5, et ses fonctions d'écriture rejouées, pour
les essais sous le bac (X64, R64). Seul Hermes y est rejoué, jamais notre code ; le test frère
sur son vrai code est dans test_hermes_reel.py (part hors du bac).

Repris de ~/.hermes/hermes-agent (v0.22.5), cité :
- les colonnes utiles de `tasks` (hermes_cli/kanban_db.py:776-870 : id, title, body, assignee,
  status, created_by, created_at, claim_lock, idempotency_key, current_run_id, block_kind,
  block_recurrences) et `task_events` (893-900) ; dates en secondes, charge en JSON ou NULL
  (`_append_event`, 1845-1853) ;
- `create_task` (1156-1325) : une carte non archivée qui porte déjà la clé d'idempotence est
  rendue au lieu d'un doublon (1226-1232) ; `initial_status="blocked"` fait naître la carte
  bloquée (kanban_db_graph.py:45-46), sinon `ready` sans parent ; événement `created`
  (1284-1302), puis `blocked` {reason: "initial_status", status, actor} (1304-1310) ;
- `block_task` (3124-3215) : une carte bloquée sans type et sans run se classe sur place
  (3157-3171 : block_kind, block_recurrences 1, événement `blocked` {kind, reason,
  classified_in_place}) ; depuis `running` ou `ready`, `_route_block` (3218-3245) : même genre
  qu'avant, récidive + 1, et à BLOCK_RECURRENCE_LIMIT = 2 (114) la carte part en `triage`
  (événement `block_loop_detected`) ;
- `unblock_task` (3560-3600) : `blocked` ou `scheduled` vers `ready` (aucun parent ici), le
  genre gardé (3581-3585), événement `unblocked` sans charge (3593-3600) ;
- le filtre du répartiteur, `_has_spawnable` (hermes_cli/kanban_db_dispatch.py:1792-1804) :
  seules les cartes à assigné non nul et sans verrou sont réclamées.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
import time
from pathlib import Path

SCHEMA = """
CREATE TABLE tasks (
    id                TEXT PRIMARY KEY,
    title             TEXT NOT NULL,
    body              TEXT,
    assignee          TEXT,
    status            TEXT NOT NULL,
    created_by        TEXT,
    created_at        INTEGER NOT NULL,
    claim_lock        TEXT,
    idempotency_key   TEXT,
    current_run_id    INTEGER,
    block_kind        TEXT,
    block_recurrences INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE task_events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    TEXT NOT NULL,
    run_id     INTEGER,
    kind       TEXT NOT NULL,
    payload    TEXT,
    created_at INTEGER NOT NULL
);
"""
GENRES = {
    "needs_input",
    "capability",
    "transient",
}  # kanban_db.py:110, sans `dependency`
LIMITE_RECIDIVE = 2  # BLOCK_RECURRENCE_LIMIT, kanban_db.py:114
RECLAMABLES = (  # _has_spawnable, kanban_db_dispatch.py:1792-1797
    "SELECT DISTINCT assignee FROM tasks "
    "WHERE status = ? AND assignee IS NOT NULL AND claim_lock IS NULL"
)


def ouvrir(chemin: Path) -> sqlite3.Connection:
    """La base du board, créée à la forme de Hermes si elle manque."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    neuve = not chemin.exists()
    conn = sqlite3.connect(chemin)
    conn.row_factory = sqlite3.Row
    if neuve:
        conn.executescript(SCHEMA)
    return conn


class Tableau:
    """Les fonctions de hermes_cli.kanban_db qu'emploie le code neuf, sur une base à sa forme.
    `appels` garde chaque appel : le test voit ce que notre code a demandé à Hermes."""

    def __init__(self) -> None:
        self.appels: list[tuple] = []

    def _evenement(self, conn, carte: str, sorte: str, charge: dict | None) -> None:
        conn.execute(
            "INSERT INTO task_events (task_id, run_id, kind, payload, created_at) "
            "VALUES (?, NULL, ?, ?, ?)",
            (carte, sorte, json.dumps(charge) if charge else None, int(time.time())),
        )

    def create_task(self, conn, *, title, body=None, assignee=None, created_by=None,
                    idempotency_key=None, initial_status="running") -> str:  # fmt: skip
        self.appels.append(("create_task", idempotency_key, assignee, initial_status))
        if not title or not title.strip():
            raise ValueError("title is required")
        if initial_status not in ("running", "blocked"):
            raise ValueError("initial_status must be one of ['blocked', 'running']")
        if idempotency_key:
            deja = conn.execute(
                "SELECT id FROM tasks WHERE idempotency_key = ? AND status != 'archived' "
                "ORDER BY created_at DESC LIMIT 1",
                (idempotency_key,),
            ).fetchone()
            if deja:
                return deja[0]
        ident = "t_" + secrets.token_hex(4)  # _new_task_id, kanban_db.py:987-990
        statut = "blocked" if initial_status == "blocked" else "ready"
        conn.execute(
            "INSERT INTO tasks (id, title, body, assignee, status, created_by, created_at, "
            "idempotency_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (ident, title.strip(), body, assignee, statut, created_by, int(time.time()),
             idempotency_key),
        )  # fmt: skip
        self._evenement(conn, ident, "created", {"assignee": assignee, "status": statut,
                        "parents": [], "workspace_kind": "scratch"})  # fmt: skip
        if statut == "blocked":
            self._evenement(conn, ident, "blocked", {"reason": "initial_status",
                            "status": "blocked", "actor": created_by or "user"})  # fmt: skip
        conn.commit()
        return ident

    def block_task(self, conn, task_id, *, reason=None, kind=None) -> bool:
        self.appels.append(("block_task", task_id, kind))
        if kind is not None and kind not in GENRES:
            raise ValueError(f"genre hors de l'essai : {kind}")
        ligne = conn.execute(
            "SELECT status, block_kind, block_recurrences, current_run_id FROM tasks "
            "WHERE id = ?",
            (task_id,),
        ).fetchone()
        if ligne is None:
            return False
        if ligne["status"] == "blocked":
            return self._classer_sur_place(conn, task_id, ligne, reason, kind)
        if ligne["status"] not in ("running", "ready"):
            return False
        meme = ligne["block_kind"] == kind
        recidive = int(ligne["block_recurrences"] or 0) + 1 if meme else 1
        charge = {"reason": reason, "kind": kind, "recurrences": recidive,
                  "source_status": "ready"}  # fmt: skip
        statut, sorte = "blocked", "blocked"
        if recidive >= LIMITE_RECIDIVE:
            charge["limit"] = LIMITE_RECIDIVE
            statut, sorte = "triage", "block_loop_detected"
        conn.execute(
            "UPDATE tasks SET status = ?, block_kind = ?, block_recurrences = ?, "
            "current_run_id = NULL, claim_lock = NULL WHERE id = ?",
            (statut, kind, recidive, task_id),
        )
        self._evenement(conn, task_id, sorte, charge)
        conn.commit()
        return True

    def _classer_sur_place(self, conn, task_id, ligne, reason, kind) -> bool:
        if kind is None or ligne["block_kind"] is not None or ligne["current_run_id"]:
            return False
        conn.execute(
            "UPDATE tasks SET block_kind = ?, block_recurrences = 1 WHERE id = ?",
            (kind, task_id),
        )
        self._evenement(conn, task_id, "blocked",
                        {"kind": kind, "reason": reason, "classified_in_place": True})  # fmt: skip
        conn.commit()
        return True

    def unblock_task(self, conn, task_id) -> bool:
        self.appels.append(("unblock_task", task_id))
        fait = conn.execute(
            "UPDATE tasks SET status = 'ready', current_run_id = NULL "
            "WHERE id = ? AND status IN ('blocked', 'scheduled')",
            (task_id,),
        ).rowcount
        if fait != 1:
            return False
        self._evenement(conn, task_id, "unblocked", None)
        conn.commit()
        return True

    # ------------------------------------------------- les gestes hors de notre code

    def prendre(self, conn, task_id, run_id: int = 1) -> None:
        """Le répartiteur réclame la carte de son assigné : elle passe `running`."""
        conn.execute(
            "UPDATE tasks SET status = 'running', current_run_id = ?, claim_lock = 'essai' "
            "WHERE id = ? AND status = 'ready' AND assignee IS NOT NULL",
            (run_id, task_id),
        )
        conn.commit()

    def archiver(self, conn, task_id) -> None:
        """Le Monarque archive la carte (statut `archived`, événement `archived`)."""
        conn.execute("UPDATE tasks SET status = 'archived' WHERE id = ?", (task_id,))
        self._evenement(conn, task_id, "archived", None)
        conn.commit()


def reclamables(conn, statut: str) -> list[str]:
    """Les assignés que le répartiteur réclamerait dans ce statut (_has_spawnable)."""
    return [r[0] for r in conn.execute(RECLAMABLES, (statut,)).fetchall()]


def carte(conn, ident: str) -> dict:
    ligne = conn.execute("SELECT * FROM tasks WHERE id = ?", (ident,)).fetchone()
    return dict(ligne) if ligne else {}


def evenements(conn, ident: str) -> list[tuple[str, dict | None]]:
    lignes = conn.execute(
        "SELECT kind, payload FROM task_events WHERE task_id = ? ORDER BY id", (ident,)
    ).fetchall()
    return [(k, json.loads(p) if p else None) for k, p in lignes]
