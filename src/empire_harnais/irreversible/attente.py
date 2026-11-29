"""Quelles cartes attendent le Monarque (R64, W3 ; reprise W3b) : lu au Tableau, en lecture seule.

Une carte attend le Monarque quand elle est dans un statut que `unblock_task` lève, `blocked` ou
`scheduled` (hermes_cli/kanban_db.py:3586-3590), et que sa réserve est ouverte : un événement
`blocked` d'un genre réservé (`needs_input` toujours, plus `irreversible.genres_du_monarque`)
qu'aucune levée n'a suivi. Le genre d'un `blocked` est son `kind` (_route_block, kanban_db.py:
3235-3244 ; classement sur place, 3168-3170), ou `porte_initiale` pour une carte née bloquée
sans type (raison « initial_status », 1304-1310).

Pourquoi les événements, et pas le seul `block_kind` :
- `schedule_task` garde le `block_kind` (kanban_db.py:3876-3884) : une carte `needs_input` mise
  en attente le porte encore, et `unblock_task` la lève (3589). Le second Contrôleur de W3 a
  levé ainsi une demande de go : la carte en attente reste réservée tant que rien ne l'a levée ;
- `unblock_task` garde aussi le `block_kind`, exprès (3581-3585) : après un go donné par le
  Monarque, la carte le porte toujours. Une mise en attente ordinaire qui suit n'est pas une
  demande : l'orchestrateur la relève, et le go ne revient pas (carte.go_accorde : `scheduled`
  clôt la demande) ;
- un agent peut classer sur place une carte née bloquée (`block_task` avec un genre, 3157-3171) :
  le `block_kind` devient ordinaire, mais la réserve ouverte par la naissance reste.
Hermes juge de même qu'un blocage est « collant » par son dernier événement `blocked` ou
`unblocked` (_has_sticky_block, kanban_db.py:1989-1995). Repli : une carte en attente dont aucun
événement `blocked` n'est lisible attend le Monarque si son `block_kind` est réservé.

Ce qui lève la réserve : une levée réelle du statut (`unblocked`, 3593-3600 ; `promoted_manual`,
3525 ; `promoted`, 2089-2090 ; un `status` du Tableau hors attente, plugins/kanban/dashboard/
plugin_api.py:779-781 ; `reclaimed`), ou la fin de la carte (`completed`, `archived`).
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux.reglages import attente_verrou_ms
from empire_harnais.flux.sessions import ouvrir_lecture_seule
from empire_harnais.irreversible import carte

TOUJOURS = (
    "needs_input"  # aucun agent ne le lève, quel que soit le réglage (W3, EX-107)
)
PORTE_INITIALE = "porte_initiale"
GENRES_DEFAUT = (TOUJOURS, PORTE_INITIALE)
# Les statuts que unblock_task lève (kanban_db.py:3589).
EN_ATTENTE = frozenset({"blocked", "scheduled"})
LEVEES = frozenset(
    {
        "unblocked",
        "promoted",
        "promoted_manual",
        "reclaimed",
        "status",
        "completed",
        "archived",
    }
)
LOT = 500  # paramètres par requête, sous la limite de SQLite
REQUETE_EVENEMENTS = (
    "SELECT kind, payload FROM task_events WHERE task_id = ? "
    f"AND kind IN ({', '.join('?' * (len(LEVEES) + 1))}) ORDER BY id"
)


def genres(reglages: dict[str, Any]) -> frozenset[str]:
    """Les genres réservés au Monarque : `needs_input` toujours, plus ceux du réglage."""
    brut = config.valeur(reglages, "irreversible.genres_du_monarque", GENRES_DEFAUT)
    return frozenset(str(g) for g in (brut or ())) | {TOUJOURS}


def _bases(reglages: dict[str, Any], environ: Mapping[str, str]) -> list[Path]:
    bases = carte.bases_pour_carte(reglages, environ)
    epinglee = (environ.get("HERMES_KANBAN_DB") or "").strip()
    if epinglee and not Path(epinglee).is_file():
        raise sqlite3.OperationalError(f"Tableau épinglé absent : {epinglee}")
    return [b for b in bases if b.is_file()]


def _lignes(con: sqlite3.Connection, ids: list[str]) -> list[tuple[str, str, Any]]:
    """(id, status, block_kind) des cartes nommées ; block_kind None sur un schéma ancien."""
    trous = ", ".join("?" * len(ids))
    try:
        sql = f"SELECT id, status, block_kind FROM tasks WHERE id IN ({trous})"
        return [tuple(x) for x in con.execute(sql, ids).fetchall()]
    except sqlite3.OperationalError as exc:
        if "block_kind" not in str(exc):
            raise
        sql = f"SELECT id, status, NULL FROM tasks WHERE id IN ({trous})"
        return [tuple(x) for x in con.execute(sql, ids).fetchall()]


def _charge(brute: Any) -> dict:
    try:
        charge = json.loads(brute) if brute else {}
    except ValueError:
        charge = {}
    return charge if isinstance(charge, dict) else {}


def genre_du_blocage(charge: dict) -> str | None:
    """Le genre d'un événement `blocked` : son kind, ou la porte initiale d'une carte née bloquée."""
    if charge.get("kind"):
        return str(charge["kind"])
    return PORTE_INITIALE if charge.get("reason") == "initial_status" else None


def reserve(
    con: sqlite3.Connection, ident: str, reserves: frozenset[str]
) -> bool | None:
    """Vrai si un `blocked` réservé n'a été suivi d'aucune levée ; None sans aucun `blocked`."""
    lignes = con.execute(REQUETE_EVENEMENTS, (ident, "blocked", *LEVEES)).fetchall()
    ouverte, vu = False, False
    for sorte, brute in lignes:
        charge = _charge(brute)
        if sorte == "blocked":
            vu = True
            ouverte = ouverte or genre_du_blocage(charge) in reserves
        elif not (sorte == "status" and charge.get("status") in EN_ATTENTE):
            ouverte = False
    return ouverte if vu else None


def _attend(
    con: sqlite3.Connection, ident: str, statut: str, genre: Any, reserves
) -> bool:
    if statut not in EN_ATTENTE:
        return False
    if statut == "blocked" and genre and str(genre) in reserves:
        return True
    ouverte = reserve(con, ident, reserves)
    if ouverte is None:  # aucun événement lisible : le block_kind seul décide
        return bool(genre) and str(genre) in reserves
    return ouverte


def etat(
    reglages: dict[str, Any], environ: Mapping[str, str], candidats: Iterable[str]
) -> tuple[list[str], set[str]]:
    """(cartes qui attendent le Monarque, cartes connues) parmi les candidats, sur chaque board ;
    lève sqlite3.Error ou OSError si un Tableau est illisible."""
    voulus = list(dict.fromkeys(candidats))
    reserves, attendues, connues = genres(reglages), [], set()
    delai = attente_verrou_ms(reglages)
    for base in _bases(reglages, environ):
        con = ouvrir_lecture_seule(base, delai)
        try:
            for debut in range(0, len(voulus), LOT):
                for ident, statut, genre in _lignes(con, voulus[debut : debut + LOT]):
                    connues.add(ident)
                    if _attend(con, ident, statut, genre, reserves):
                        attendues.append(ident)
        finally:
            con.close()
    return sorted(set(attendues)), connues
