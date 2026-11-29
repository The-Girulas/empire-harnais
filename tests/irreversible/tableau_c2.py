"""Le Tableau d'essai du paquet C2 : les trois gestes de la relance sur une base au schéma de Hermes.

Une base par board, comme Hermes (`kanban/boards/<slug>/kanban.db`). Colonnes de Hermes v0.22.5 :
`tasks` (hermes_cli/kanban_db.py:776-781, `block_kind` compris), `task_comments` (885-891),
`task_events` (893-900). Les gestes suivent le noyau :
- `commenter` comme `add_comment` (kanban_db.py:1670-1685) : auteur et corps non vides, carte
  connue, puis l'événement `commented` ;
- `bloquer` comme `block_task` (kanban_db.py:3124-3215) : seulement depuis `running` ou `ready`,
  sinon rien ne change (Hermes rend faux) ; l'événement `blocked` porte `reason` et `kind`.
Le Tableau de production est celui du paquet ; celui-ci ne remplace que Hermes, jamais le harnais.
"""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path

# Le bloc `alertes` de l'instance (empire.yaml:304-314), posé dans l'empire.yaml d'essai.
ALERTES = {
    "niveaux": {
        "N1": {"delai": "immediat", "regroupe": False},
        "N2": {"delai": "immediat", "regroupe": True},
        "N3": {"delai": "prochain_briefing", "regroupe": False},
        "N4": {"delai": "briefing_matin_ou_soir", "regroupe": False},
        "N5": {"delai": "registre", "regroupe": False},
    },
    "discord": ["N1", "N2"],
    "briefing": ["N3", "N4"],
    "registre": ["N5"],
    "seuil_incident": None,
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT, assignee TEXT,
    status TEXT NOT NULL, created_at INTEGER NOT NULL, block_kind TEXT
);
CREATE TABLE IF NOT EXISTS task_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, author TEXT NOT NULL,
    body TEXT NOT NULL, created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS task_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT NOT NULL, run_id INTEGER,
    kind TEXT NOT NULL, payload TEXT, created_at INTEGER NOT NULL
);
"""


class TableauEssai:
    """Les gestes de Hermes sur des bases synthétiques ; chaque geste est aussi noté."""

    def __init__(self, racine: Path):
        self.racine = Path(racine)
        self.blocages: list[tuple[str, str, str, str]] = []
        self.commentes: list[tuple[str, str, str, str]] = []

    # ------------------------------------------------------------ la base

    def chemin_db(self, board: str) -> Path:
        if board == "default":
            return self.racine / "kanban.db"
        return self.racine / "kanban" / "boards" / board / "kanban.db"

    def _ouvrir(self, board: str) -> sqlite3.Connection:
        chemin = self.chemin_db(board)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(chemin)
        con.executescript(SCHEMA)
        return con

    def creer(self, board: str, carte: str, statut: str = "running",
              assigne: str = "chasseur") -> None:  # fmt: skip
        con = self._ouvrir(board)
        with con:
            con.execute(
                "INSERT INTO tasks (id, title, body, assignee, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (carte, f"Carte {carte}", "", assigne, statut, int(time.time())),
            )
        con.close()

    def etat(self, board: str, carte: str) -> tuple[str, str | None]:
        con = self._ouvrir(board)
        try:
            ligne = con.execute(
                "SELECT status, block_kind FROM tasks WHERE id = ?", (carte,)
            ).fetchone()
        finally:
            con.close()
        if ligne is None:
            raise LookupError(carte)
        return ligne[0], ligne[1]

    def debloquer(self, board: str, carte: str) -> None:
        """Le déblocage du Monarque (`unblock_task`, kanban_db.py:3560-3600) : la carte revient
        prête, son `block_kind` gardé."""
        con = self._ouvrir(board)
        with con:
            con.execute("UPDATE tasks SET status = 'ready' WHERE id = ?", (carte,))
            self._evenement(con, carte, "unblocked", None)
        con.close()

    def ajouter_commentaire(
        self, board: str, carte: str, auteur: str, corps: str
    ) -> None:
        """Un commentaire écrit par un autre que le plugin (un worker, `kanban_comment`)."""
        con = self._ouvrir(board)
        with con:
            con.execute(
                "INSERT INTO task_comments (task_id, author, body, created_at) "
                "VALUES (?, ?, ?, ?)",
                (carte, auteur, corps, int(time.time())),
            )
        con.close()

    @staticmethod
    def _evenement(con: sqlite3.Connection, carte: str, sorte: str, charge) -> None:
        con.execute(
            "INSERT INTO task_events (task_id, kind, payload, created_at) VALUES (?, ?, ?, ?)",
            (
                carte,
                sorte,
                None if charge is None else json.dumps(charge),
                int(time.time()),
            ),
        )

    # ------------------------------------------------------------ les trois gestes

    def commentaires(self, board: str, carte: str) -> list[tuple[str, str]]:
        con = self._ouvrir(board)
        try:
            lignes = con.execute(
                "SELECT author, body FROM task_comments WHERE task_id = ? ORDER BY id",
                (carte,),
            ).fetchall()
        finally:
            con.close()
        return [(a, b) for a, b in lignes]

    def commenter(self, board: str, carte: str, auteur: str, corps: str) -> None:
        if not isinstance(corps, str) or not corps.strip():
            raise ValueError("comment body is required")
        if not isinstance(auteur, str) or not auteur.strip():
            raise ValueError("comment author is required")
        con = self._ouvrir(board)
        try:
            with con:
                if (
                    con.execute("SELECT 1 FROM tasks WHERE id = ?", (carte,)).fetchone()
                    is None
                ):
                    raise ValueError(f"unknown task {carte}")
                con.execute(
                    "INSERT INTO task_comments (task_id, author, body, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (carte, auteur.strip(), corps.strip(), int(time.time())),
                )
                self._evenement(
                    con, carte, "commented", {"author": auteur, "len": len(corps)}
                )
        finally:
            con.close()
        self.commentes.append((board, carte, auteur, corps))

    def bloquer(self, board: str, carte: str, raison: str, kind: str) -> None:
        self.blocages.append((board, carte, raison, kind))
        con = self._ouvrir(board)
        try:
            with con:
                n = con.execute(
                    "UPDATE tasks SET status = 'blocked', block_kind = ? "
                    "WHERE id = ? AND status IN ('running', 'ready')",
                    (kind, carte),
                ).rowcount
                if n == 1:
                    self._evenement(
                        con, carte, "blocked", {"reason": raison, "kind": kind}
                    )
        finally:
            con.close()


class TableauSansBlocage(TableauEssai):
    """Un Tableau dont le blocage échoue (base verrouillée, Hermes en panne)."""

    def bloquer(self, board: str, carte: str, raison: str, kind: str) -> None:
        self.blocages.append((board, carte, raison, kind))
        raise sqlite3.OperationalError("database is locked")


class TableauSansCommentaire(TableauEssai):
    """Un Tableau dont le commentaire échoue."""

    def commenter(self, board: str, carte: str, auteur: str, corps: str) -> None:
        raise sqlite3.OperationalError("database is locked")
