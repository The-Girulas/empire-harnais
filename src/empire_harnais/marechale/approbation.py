"""Le taux d'approbation des retours, par type de retour (décision 14 du suivi, A1-12).

Seul le suivi est ici : le passage en simple notification de ce qui est toujours approuvé
attend sa borne, `long_cours.retours_conversion_notification`, en J4.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any


def _verifier(rang: int, retour: Any) -> tuple[str, bool]:
    if not isinstance(retour, dict):
        raise ValueError(f"rang {rang} : un retour est une table {{type, approuve}}")
    type_ = retour.get("type")
    if not isinstance(type_, str) or not type_.strip():
        raise ValueError(f"rang {rang} : le type manque ou est vide")
    approuve = retour.get("approuve")
    if not isinstance(approuve, bool):
        raise ValueError(
            f"rang {rang} : approuve doit être un booléen, pas {approuve!r}"
        )
    return type_, approuve


def taux_approbation(retours: Iterable[Any]) -> dict[str, dict[str, Any]]:
    """Pour chaque type : {nombre, approuves, taux}. Un retour refusé lève ValueError, avec son
    rang compté à partir de 1. Une liste vide rend {}."""
    lus = [_verifier(rang, r) for rang, r in enumerate(retours, start=1)]
    types = dict.fromkeys(t for t, _ in lus)
    resultat = {}
    for type_ in types:
        votes = [a for t, a in lus if t == type_]
        approuves = sum(votes)
        resultat[type_] = {
            "nombre": len(votes),
            "approuves": approuves,
            "taux": approuves / len(votes),
        }
    return resultat
