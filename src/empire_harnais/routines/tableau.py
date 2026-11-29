"""La lecture du Tableau de Hermes v0.22.5 pour les routines, en lecture seule.

Chaque base se lit par copie privée, en mode `ro` (`cartes.commun.lire_copie`), aux lieux que Hermes
donne : `<chemins.hermes>/kanban.db` pour `default`, `<chemins.hermes>/kanban/boards/<slug>/
kanban.db` sinon (`flux.kanban.chemin_board` ; hermes_cli/kanban_db.py:400-414, 562-565).
Schéma : hermes_cli/kanban_db.py:776-971.

Seuls servent la sorte, la carte, le board, les dates et les compteurs. Les colonnes de contenu
(`payload`, `summary`, `error`, `result`, `body`, `title`) ne sont jamais lues ; de `task_runs`,
seule `metadata` l'est, pour le chemin de la sortie d'étape qu'elle nomme
(`observateur.cloture.arguments_de_cloture`, puis `patron.passation.chemin_sortie`, comme
`irreversible/branchement.py` la lit). La nature d'un blocage (`tasks.block_kind`) se lit
aussi, quand la base la porte : la relance de V2-6 ne touche pas une carte en `needs_input`.
"""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.kanban import chemin_board
from empire_harnais.cartes.commun import lire_copie
from empire_harnais.observateur.cloture import arguments_de_cloture
from empire_harnais.patron.documents import ErreurDocument, lire_document
from empire_harnais.patron.passation import chemin_sortie

FERMES = ("done", "archived")

REQ_CARTES = "SELECT id, status, created_at FROM tasks ORDER BY created_at, id"
REQ_ABONNEES = "SELECT DISTINCT task_id FROM kanban_notify_subs"
REQ_NATURES = (
    "SELECT id, block_kind FROM tasks WHERE block_kind IS NOT NULL AND block_kind != ''"
)
REQ_EVENEMENTS = "SELECT id, task_id, kind FROM task_events WHERE id > ? ORDER BY id"
REQ_COMPTES = (
    "SELECT task_id, kind, COUNT(*) FROM task_events "
    "WHERE kind IN ('blocked', 'changes_requested', 'block_loop_detected') "
    "GROUP BY task_id, kind"
)
REQ_RUNS = (
    "SELECT task_id, id, ended_at, metadata FROM task_runs "
    "WHERE metadata IS NOT NULL AND ended_at IS NOT NULL ORDER BY ended_at, id"
)


@dataclass
class Carte:
    ident: str
    statut: str
    creee_a: int

    @property
    def ouverte(self) -> bool:
        return self.statut not in FERMES


@dataclass
class Board:
    """Ce que le suivi et le briefing lisent d'un board."""

    nom: str
    cartes: dict[str, Carte] = field(default_factory=dict)
    abonnees: set[str] = field(default_factory=set)
    evenements: list[tuple[int, str, str]] = field(default_factory=list)
    comptes: Counter = field(default_factory=Counter)
    # carte -> [(fin du run, métadonnées)], du run qui finit le plus tôt au plus tard
    runs: dict[str, list[tuple[int, dict[str, Any]]]] = field(default_factory=dict)
    # carte -> nature de son blocage (`tasks.block_kind`), quand la base la porte
    natures: dict[str, str] = field(default_factory=dict)

    def ouvertes(self) -> list[Carte]:
        return [c for c in self.cartes.values() if c.ouverte]


def _metadata(brut: Any) -> dict[str, Any] | None:
    try:
        meta = json.loads(brut) if isinstance(brut, str) else None
    except ValueError:
        return None
    return meta if isinstance(meta, dict) else None


def lire_board(
    reglages: dict[str, Any], nom: str, depuis: int | None = None
) -> Board | None:
    """Le board `nom`, ou None si sa base n'existe pas. `depuis` : lire aussi les événements
    après cet identifiant (le curseur du suivi) ; None : ne pas les lire."""
    chemin = chemin_board(rg.dossier_hermes(reglages), nom)
    if not chemin.is_file():
        return None
    board = Board(nom)
    with lire_copie(
        chemin,
        rg.attente_verrou_ms(reglages),
        reglages,
        prefixe="empire-tableau-",
        garde=rg.dossier_hermes(reglages),
    ) as con:
        for ident, statut, creee in con.execute(REQ_CARTES):
            board.cartes[str(ident)] = Carte(str(ident), str(statut), int(creee or 0))
        board.abonnees = {str(x) for (x,) in con.execute(REQ_ABONNEES)}
        try:
            board.natures = {str(i): str(k) for i, k in con.execute(REQ_NATURES)}
        except sqlite3.OperationalError:
            board.natures = {}  # une base d'avant la colonne : aucune nature lue
        for carte, sorte, nombre in con.execute(REQ_COMPTES):
            board.comptes[(str(carte), str(sorte))] = int(nombre)
        for carte, _ident, fin, brut in con.execute(REQ_RUNS):
            meta = _metadata(brut)
            if meta is not None:
                board.runs.setdefault(str(carte), []).append((int(fin), meta))
        if depuis is not None:
            board.evenements = [
                (int(i), str(c), str(s))
                for i, c, s in con.execute(REQ_EVENEMENTS, (int(depuis),))
            ]
    return board


def _document(meta: dict[str, Any]) -> dict[str, Any] | None:
    """La sortie d'étape que nomment les métadonnées d'un run, lue par l'API du patron."""
    chemin = chemin_sortie(arguments_de_cloture(meta))
    if not chemin:
        return None
    try:
        return lire_document(chemin)
    except (ErreurDocument, OSError, UnicodeDecodeError):
        return None


def estimation(board: Board, carte: str) -> tuple[str, int] | None:
    """`estimation_courante` (patron/contrats.yaml:506) de la sortie du run qui finit le plus
    tard parmi ceux qui en nomment une, avec la fin de ce run."""
    for fin, meta in reversed(board.runs.get(carte, [])):
        doc = _document(meta)
        texte = doc.get("estimation_courante") if doc else None
        if isinstance(texte, str) and texte.strip():
            return texte, fin
    return None


def _date(brut: Any) -> dt.date | None:
    if isinstance(brut, dt.datetime):
        return brut.date()
    if isinstance(brut, dt.date):
        return brut
    if isinstance(brut, str):
        try:
            return dt.date.fromisoformat(brut.strip())
        except ValueError:
            return None
    return None


def echeance(board: Board, carte: str) -> dt.date | None:
    """Le champ `echeance` (patron/contrats.yaml:206) de la fiche de classement (étape 1) que
    nomme le run le plus récent qui en nomme une ; None sans fiche connue."""
    for _fin, meta in reversed(board.runs.get(carte, [])):
        doc = _document(meta)
        if doc and doc.get("etape") == 1 and "echeance" in doc:
            return _date(doc.get("echeance"))
    return None


def date_locale(secondes: float) -> dt.date:
    return dt.datetime.fromtimestamp(secondes).date()
