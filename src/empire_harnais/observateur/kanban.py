"""Le Tableau de Hermes, lu en lecture seule : la carte, son run de clôture, ses runs.

La base est ouverte en mode `ro` par l'ouvreur du flux (`flux.sessions.ouvrir_lecture_seule`),
au chemin que donne le lecteur de task_events du flux (`flux.kanban.chemin_board`). Colonnes
lues (Hermes v0.22.5) : `tasks` (hermes_cli/kanban_db.py:776-877, `block_kind` 869 et
`block_recurrences` 870-876), `task_runs` (909-933 : `outcome` vaut `completed`, `stale`,
`blocked`… ; `metadata` porte les métadonnées de clôture, kanban_db.py:1871-1885).
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from empire_harnais.flux.kanban import boards_trouves, chemin_board
from empire_harnais.flux.sessions import ouvrir_lecture_seule
from empire_harnais.observateur import reglages as R


@dataclass(frozen=True)
class Carte:
    id: str
    titre: str
    corps: str | None
    assigne: str | None
    statut: str
    block_kind: str | None = None
    block_recurrences: int = 0


@dataclass(frozen=True)
class Run:
    id: int
    carte: str
    profil: str | None
    outcome: str | None
    fin: int | None
    metadata: dict[str, Any] = field(default_factory=dict)
    # Le run a été ouvert par une prise de worker : il porte `claim_lock` (kanban_db.py:2148-2160)
    # ou `worker_pid` (kanban_db_dispatch.py:1512, 1535), gardés sur le run clos (`_end_run`,
    # kanban_db.py:1855-1886). Un run fabriqué à la clôture d'une carte jamais prise n'a ni l'un
    # ni l'autre (`_synthesize_ended_run`, kanban_db.py:1938-1972). Aucune valeur n'est gardée.
    pris: bool = False


@dataclass(frozen=True)
class Bornes:
    """Les bornes d'une carte, colonnes de `tasks` (kanban_db.py:814-866) que reprend
    `hermes kanban create` (--max-runtime, --max-retries, --model, --provider,
    hermes_cli/kanban_parser.py:181-206 ; hermes_cli/kanban.py:356-373)."""

    max_runtime: int | None = None
    max_retries: int | None = None
    modele: str | None = None
    fournisseur: str | None = None


def chemin_db(reglages: dict[str, Any], board: str) -> Path:
    """`<chemins.hermes>/kanban.db` pour `default`, sinon `<…>/kanban/boards/<b>/kanban.db`."""
    return chemin_board(R.dossier_hermes(reglages), board)


def ouvrir(db: Path, reglages: dict[str, Any]) -> sqlite3.Connection:
    """Connexion en lecture seule ; une base absente lève (le mode `ro` ne crée rien)."""
    if not Path(db).is_file():
        raise FileNotFoundError(f"base du Tableau absente : {db}")
    con = ouvrir_lecture_seule(Path(db), R.delai_lecture_ms(reglages))
    con.row_factory = sqlite3.Row
    return con


def _metadata(brut: Any) -> dict[str, Any]:
    if not brut:
        return {}
    try:
        donnees = json.loads(brut)
    except (TypeError, ValueError):
        return {}
    return donnees if isinstance(donnees, dict) else {}


def lire_carte(con: sqlite3.Connection, carte: str) -> Carte | None:
    ligne = con.execute(
        "SELECT id, title, body, assignee, status, block_kind, block_recurrences "
        "FROM tasks WHERE id = ?",
        (carte,),
    ).fetchone()
    if ligne is None:
        return None
    return Carte(
        id=ligne["id"],
        titre=ligne["title"] or "",
        corps=ligne["body"],
        assigne=ligne["assignee"],
        statut=ligne["status"],
        block_kind=ligne["block_kind"],
        block_recurrences=int(ligne["block_recurrences"] or 0),
    )


def _run(ligne: sqlite3.Row) -> Run:
    return Run(
        id=int(ligne["id"]),
        carte=ligne["task_id"],
        profil=ligne["profile"],
        outcome=ligne["outcome"],
        fin=ligne["ended_at"],
        metadata=_metadata(ligne["metadata"]),
        pris=bool(ligne["pris"]),
    )


# `pris` est calculé par la base : la valeur du verrou n'est jamais lue.
COLONNES_RUN = (
    "id, task_id, profile, outcome, ended_at, metadata, "
    "(claim_lock IS NOT NULL OR worker_pid IS NOT NULL) AS pris"
)


def _entier(valeur: Any) -> int | None:
    return (
        int(valeur)
        if isinstance(valeur, int) and not isinstance(valeur, bool)
        else None
    )


def lire_bornes(con: sqlite3.Connection, carte: str) -> Bornes:
    """Les bornes de la carte ; vides si elle est absente."""
    ligne = con.execute(
        "SELECT max_runtime_seconds, max_retries, model_override, provider_override "
        "FROM tasks WHERE id = ?",
        (carte,),
    ).fetchone()
    if ligne is None:
        return Bornes()
    return Bornes(
        max_runtime=_entier(ligne["max_runtime_seconds"]),
        max_retries=_entier(ligne["max_retries"]),
        modele=ligne["model_override"] or None,
        fournisseur=ligne["provider_override"] or None,
    )


def lire_run(con: sqlite3.Connection, run_id: int | None) -> Run | None:
    if run_id is None:
        return None
    ligne = con.execute(
        f"SELECT {COLONNES_RUN} FROM task_runs WHERE id = ?", (int(run_id),)
    ).fetchone()
    return _run(ligne) if ligne is not None else None


def _porte(db: Path, carte: str, reglages: dict[str, Any]) -> bool:
    con = ouvrir(db, reglages)
    try:
        return lire_carte(con, carte) is not None
    finally:
        con.close()


def board_de_la_carte(reglages: dict[str, Any], carte: str, annonce: str) -> str | None:
    """Le board qui porte la carte : celui qu'annonce le crochet, sinon le seul autre board qui
    la porte. `_fire_task_hook` annonce le board courant du processus (kanban_db.py:165-170),
    pas celui de la base : un appel direct de `complete_task` sur un autre board l'annonce faux.
    La base du board annoncé doit exister (FileNotFoundError sinon)."""
    if _porte(chemin_db(reglages, annonce), carte, reglages):
        return annonce
    autres = [
        nom
        for nom, db in boards_trouves(reglages)
        if nom != annonce and db.is_file() and _porte(db, carte, reglages)
    ]
    return autres[0] if len(autres) == 1 else None


def reprises_en_amont(con: sqlite3.Connection, carte: str, createur: str) -> int:
    """Combien de reprises de l'observateur mènent à cette carte, elle comprise : on remonte
    tant que la carte a été créée par l'observateur (`tasks.created_by`, kanban_db.py:783)
    vers son parent (`task_links`, kanban_db.py:879-883)."""
    tentees, courante, vues = 0, carte, set()
    while courante and courante not in vues:
        vues.add(courante)
        ligne = con.execute(
            "SELECT created_by FROM tasks WHERE id = ?", (courante,)
        ).fetchone()
        if ligne is None or ligne["created_by"] != createur:
            break
        tentees += 1
        parent = con.execute(
            "SELECT parent_id FROM task_links WHERE child_id = ? ORDER BY parent_id LIMIT 1",
            (courante,),
        ).fetchone()
        courante = parent["parent_id"] if parent else None
    return tentees


def runs_de(con: sqlite3.Connection, carte: str) -> list[Run]:
    """Les runs de la carte, du plus ancien au plus récent."""
    lignes = con.execute(
        f"SELECT {COLONNES_RUN} FROM task_runs WHERE task_id = ? ORDER BY id", (carte,)
    ).fetchall()
    return [_run(ligne) for ligne in lignes]
