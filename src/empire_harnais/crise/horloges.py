"""Le calculateur des horloges légales (K-5)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from empire_harnais import config
from empire_harnais.crise import _temps
from empire_harnais.crise.modes import ActeRefuse


def regimes(reglages: dict[str, Any] | None) -> dict[str, list[str]]:
    """`crise.horloges` : chaque régime et ses jalons, dans l'ordre."""
    table = config.valeur(reglages or {}, "crise.horloges", None) or {}
    return {str(r): [str(j) for j in jalons] for r, jalons in table.items()}


def echeances(
    regime: str, depart: datetime, reglages: dict[str, Any] | None
) -> list[tuple[str, datetime]]:
    """Pour chaque jalon du régime, `(jalon, depart + jalon)`, mois et ans au calendrier."""
    table = regimes(reglages)
    if regime not in table:
        raise ActeRefuse([f"régime d'horloge inconnu : {regime!r}"])
    if not isinstance(depart, datetime) or depart.tzinfo is None:
        raise ActeRefuse(["départ sans fuseau : une heure à fuseau est exigée"])
    try:
        return [(j, _temps.ajouter(depart, j)) for j in table[regime]]
    except ValueError as e:
        raise ActeRefuse([f"régime {regime} : {e}"]) from e
