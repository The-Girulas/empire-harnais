"""La carte vue des portes : lue dans kanban.db, en lecture seule, comme Hermes l'écrit.

Schéma de Hermes v0.22.5 (hermes_cli/kanban_db.py:775-917) : `tasks` (id, body, assignee,
status, created_at), `task_events` (task_id, kind, payload JSON, created_at). Les portes ne
lisent que ce qu'elles jugent :
- le corps, qui porte l'en-tête du patron (INTERFACES § 7) ;
- les `changes_requested` (kanban_db.py:3459-3469), qui comptent au tour réel (EX-058) ;
- le relecteur du dernier `changes_requested`, que Hermes reprend quand `kanban_request_review`
  vient sans `reviewer` (`_prior_reviewer`, 3384-3398 ; appelé en 3316-3325) ;
- l'exécutant du dernier `review_requested`, à qui `kanban_request_changes` rend la carte
  (3436-3440, 3448-3456) ;
- l'espace de travail, `workspace_kind` et `workspace_path` (`_scratch_workspace`,
  kanban_db_workspace.py:335-343), que la porte de clôture lit pour la sortie jointe (HQ-1). Une
  base sans ces colonnes (les essais) les rend None.
La base s'ouvre en mode `ro` (A3, `flux.sessions.ouvrir_lecture_seule`) : jamais d'écriture.
Une base absente ou une carte inconnue rendent None : Hermes refuse lui-même la carte
(`_existing_task`, tools/kanban_tools.py:329-332). Une base illisible lève (la porte se ferme).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from empire_harnais.flux.sessions import ouvrir_lecture_seule


@dataclass(frozen=True)
class Carte:
    id: str
    corps: str
    assigne: str | None
    statut: str
    cree_le: int  # secondes depuis l'époque (tasks.created_at)
    changements: int  # nombre de changes_requested
    relecteur_precedent: str | None
    executant_en_revue: str | None
    espace_genre: str | None = None  # tasks.workspace_kind : scratch, dir, worktree
    espace_chemin: str | None = None  # tasks.workspace_path


ESPACE = ("workspace_kind", "workspace_path")


def _espace(con: sqlite3.Connection, tid: str) -> tuple[str | None, str | None]:
    """Le genre et le chemin de l'espace de travail de la carte ; (None, None) sans colonnes."""
    colonnes = {ligne[1] for ligne in con.execute("PRAGMA table_info(tasks)")}
    if not set(ESPACE) <= colonnes:
        return None, None
    ligne = con.execute(
        "SELECT workspace_kind, workspace_path FROM tasks WHERE id = ?", (tid,)
    ).fetchone()
    return (_nom(ligne[0]), _nom(ligne[1])) if ligne else (None, None)


def _charge(brut: Any) -> dict[str, Any]:
    try:
        donnees = json.loads(brut) if brut else {}
    except (TypeError, ValueError):
        return {}
    return donnees if isinstance(donnees, dict) else {}


def _nom(valeur: Any) -> str | None:
    return valeur.strip() if isinstance(valeur, str) and valeur.strip() else None


def _dernier(con: sqlite3.Connection, tid: str, sorte: str) -> dict[str, Any]:
    ligne = con.execute(
        "SELECT payload FROM task_events WHERE task_id = ? AND kind = ? "
        "ORDER BY id DESC LIMIT 1",
        (tid, sorte),
    ).fetchone()
    return _charge(ligne[0]) if ligne else {}


def lire_carte(chemin_db: Path, tid: str, delai_ms: int = 200) -> Carte | None:
    """La carte `tid` de la base, ou None si la base ou la carte n'existe pas."""
    chemin = Path(chemin_db)
    if not chemin.is_file():
        return None
    with closing(ouvrir_lecture_seule(chemin, delai_ms)) as con:
        ligne = con.execute(
            "SELECT id, body, assignee, status, created_at FROM tasks WHERE id = ?",
            (tid,),
        ).fetchone()
        if ligne is None:
            return None
        (changements,) = con.execute(
            "SELECT COUNT(*) FROM task_events WHERE task_id = ? AND kind = 'changes_requested'",
            (tid,),
        ).fetchone()
        relecteur = _nom(_dernier(con, tid, "changes_requested").get("reviewer"))
        executant = _nom(_dernier(con, tid, "review_requested").get("implementer"))
        genre, chemin_espace = _espace(con, tid)
    return Carte(
        id=ligne[0],
        corps=ligne[1] or "",
        assigne=ligne[2],
        statut=ligne[3],
        cree_le=int(ligne[4] or 0),
        changements=int(changements),
        relecteur_precedent=relecteur,
        executant_en_revue=executant,
        espace_genre=genre,
        espace_chemin=chemin_espace,
    )
