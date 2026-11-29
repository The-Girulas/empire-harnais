"""AB4 · L'historique d'intensité de R68 : le verdict d'une carte de revue close
(`historique-revues`).

Une carte de revue d'A3-4 est assignée à `profils.controleur`, porte la clé `revue-<id>` et,
pour corps, le paquet de revue consigné (`controle/paquet.py`), dont `revue.id` est cette clé
et `carte.id` la carte jugée. Le général est l'assigné de la carte jugée, lu dans la même copie :
le paquet ne le nomme pas (le Contrôleur juge sans savoir qui a fait). Le verdict vient de
`metadata` de la dernière exécution `completed`, puis `tasks.result`, puis `summary` (AB7).
Le fichier rendu est l'objet que lit `--verdict` d'A3 (`controle.routine.compter_verdict`) :
`revue`, `carte`, `general`, `statut`, `constats`.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from empire_harnais.controle._commun import RefusControle, reglage
from empire_harnais.controle.verdict import lot_du_verdict

from .commun import (
    Refus,
    derniere_completee_base,
    lire_base,
    objet_json,
    premier_porteur,
)

PREFIXE = "revue-"
COMPTES = (
    "lues",
    "non_conformes",
    "sans_general",
    "sans_verdict",
    "illisibles",
    "retenues",
)


def _carte_jugee(corps: Any, cle: str) -> str | None:
    """L'id de la carte jugée, si le corps est le paquet de revue de cette clé."""
    paquet = objet_json(corps)
    if paquet is None:
        return None
    revue, carte = paquet.get("revue"), paquet.get("carte")
    if not isinstance(revue, dict) or not isinstance(carte, dict):
        return None
    ident = carte.get("id")
    if not isinstance(ident, str) or not ident or revue.get("id") != cle:
        return None
    return ident if cle == f"{PREFIXE}{ident}" else None


def _general(con: sqlite3.Connection, carte: str) -> str | None:
    rangees = lire_base(con, "SELECT assignee FROM tasks WHERE id = ?", (carte,))
    if not rangees or not isinstance(rangees[0][0], str) or not rangees[0][0]:
        return None
    return rangees[0][0]


def lire_revues(
    con: sqlite3.Connection, reglages: dict[str, Any]
) -> tuple[dict[str, int], list[dict[str, Any]]]:
    """Les comptes, et un objet de `--verdict` par carte de revue close du Contrôleur."""
    controleur = reglage(reglages, "profils.controleur")
    comptes = dict.fromkeys(COMPTES, 0)
    retenues = []
    rangees = lire_base(
        con,
        "SELECT id, body, result, idempotency_key FROM tasks WHERE status = 'done' "
        "AND assignee = ? AND substr(idempotency_key, 1, 6) = ? "
        "ORDER BY completed_at, id",
        (controleur, PREFIXE),
    )
    for ident, corps, resultat, cle in rangees:
        comptes["lues"] += 1
        carte = _carte_jugee(corps, cle)
        if carte is None:
            comptes["non_conformes"] += 1
            continue
        general = _general(con, carte)
        if general is None:
            comptes["sans_general"] += 1
            continue
        metadata, resume = derniere_completee_base(con, ident)
        verdict = premier_porteur((metadata, resultat, resume), "statut")
        if verdict is None:
            comptes["sans_verdict"] += 1
            continue
        try:
            lot_du_verdict(verdict, reglages)
        except RefusControle:
            comptes["illisibles"] += 1
            continue
        retenues.append(
            {
                "revue": cle,
                "carte": carte,
                "general": general,
                "statut": verdict["statut"],
                "constats": verdict["constats"],
            }
        )
    comptes["retenues"] = len(retenues)
    return comptes, retenues


def choisir(retenues: list[dict[str, Any]], revue: str | None) -> dict[str, Any]:
    """La revue à rendre : celle de `--revue`, ou la seule retenue."""
    if revue is not None:
        retenues = [r for r in retenues if r["revue"] == revue]
    if not retenues:
        raise Refus("aucune carte de revue close du Contrôleur avec un verdict lisible")
    if len(retenues) > 1:
        cles = ", ".join(r["revue"] for r in retenues)
        raise Refus(
            f"{len(retenues)} revues closes ({cles}) : un fichier par revue, "
            "--revue <clé> en choisit une"
        )
    return retenues[0]
