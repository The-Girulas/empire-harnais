"""Les coordinations entre généraux, comptées par le suivi (EX-209, P23).

Une carte créée par un général et assignée à un autre est une coordination : elle compte pour
celui qui la donne et pour celui qui la reçoit. Une carte assignée à un général, créée par lui
ou par un non-général, est son travail propre. Quand un général donne plus qu'il ne reçoit et
ne traite, au-delà de `suivi.coordination_min`, la coordination coûte plus que le travail : une
alerte N4. Les généraux sont les clés de `generaux` ; les cartes sont celles des boards de
production, lues par copie (`creator` et `assignee` de `tasks`, `kanban_db.py:780-783`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from empire_harnais import config

from . import cles, lectures
from .tableau import Board

SORTE = "coordination"


@dataclass(frozen=True)
class Comptes:
    paires: dict[tuple[str, str], int]
    par_general: dict[str, dict[str, int]]


def _generaux(reglages: dict[str, Any]) -> list[str]:
    table = config.valeur(reglages, "generaux", None)
    return [str(g) for g in table] if isinstance(table, dict) else []


def compter(reglages: dict[str, Any], lus: list[tuple[Board, bool]]) -> Comptes:
    generaux = _generaux(reglages)
    paires: dict[tuple[str, str], int] = {}
    par = {g: {"donnees": 0, "recues": 0, "propres": 0} for g in generaux}
    for board, campagne in lus:
        if campagne or not generaux:
            continue
        with lectures.ouvrir(reglages, board.nom) as con:
            rangees = (
                []
                if con is None
                else con.execute("SELECT created_by, assignee FROM tasks").fetchall()
            )
        for createur, assigne in rangees:
            if assigne not in par:
                continue
            if createur in par and createur != assigne:
                paires[(createur, assigne)] = paires.get((createur, assigne), 0) + 1
                par[createur]["donnees"] += 1
                par[assigne]["recues"] += 1
            else:
                par[assigne]["propres"] += 1
    return Comptes(paires, par)


def en_memoire(comptes: Comptes) -> dict[str, Any]:
    """Les comptes, sérialisables : `{"paires": {"a>b": n}, "par_general": {...}}`."""
    return {
        "paires": {f"{a}>{b}": n for (a, b), n in comptes.paires.items()},
        "par_general": {g: dict(v) for g, v in comptes.par_general.items()},
    }


def alertes(reglages: dict[str, Any], comptes: Comptes) -> list[tuple[str, dict]]:
    """(clé, alerte N4) de chaque général dont les cartes données atteignent
    `suivi.coordination_min` et dépassent ce qu'il reçoit et traite."""
    from .suivi import SOURCE_SUIVI

    minimum = cles.coordination_min(reglages)
    rendues = []
    for general, n in comptes.par_general.items():
        travail = n["recues"] + n["propres"]
        if n["donnees"] < minimum or n["donnees"] <= travail:
            continue
        texte = (
            f"Coordination : le général {general} a confié {n['donnees']} cartes à d'autres "
            f"généraux et en a reçu ou traité {travail} : la coordination coûte plus que "
            "le travail."
        )
        alerte = {"niveau": "N4", "texte": texte, "source": SOURCE_SUIVI, "carte": None}
        alerte |= {"sorte": SORTE}
        rendues.append((f"coordination:{general}", alerte))
    return rendues
