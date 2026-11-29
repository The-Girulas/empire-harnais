"""Les durées et les horodatages des modules `decision` et `personnel`.

Une durée suit le `$defs` `duree` du schéma : un nombre et une unité (s, min, h, j, sem, mois,
an, ans), un mois valant 30 jours et un an 365, comme `releve/reglages.py:25-29`, sans importer
ce module. Un horodatage s'écrit en ISO 8601 UTC, suffixe Z. L'heure vient toujours d'une
horloge injectée : un appel sans argument qui rend un datetime UTC conscient.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

UTC = timezone.utc

_UNITES = {
    "s": 1, "min": 60, "h": 3600, "j": 86400, "sem": 7 * 86400,
    "mois": 30 * 86400, "an": 365 * 86400, "ans": 365 * 86400,
}  # fmt: skip
_DUREE = re.compile(r"^([0-9]+)(s|min|h|j|sem|mois|an|ans)$")


def duree(texte: Any) -> timedelta:
    """« 48h » vaut 48 heures ; lève ValueError hors de la forme du schéma."""
    m = _DUREE.match(str(texte).strip())
    if not m:
        raise ValueError(f"durée illisible : {texte!r}")
    return timedelta(seconds=int(m.group(1)) * _UNITES[m.group(2)])


def iso(moment: datetime) -> str:
    """Un horodatage ISO 8601 UTC, suffixe Z, à la seconde."""
    if moment.tzinfo is None:
        raise ValueError("un datetime sans fuseau n'a pas d'heure UTC sûre")
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_iso(texte: Any) -> datetime | None:
    """Relit un horodatage ISO 8601 à fuseau ; None s'il est absent, illisible ou sans fuseau."""
    if not isinstance(texte, str) or not texte.strip():
        return None
    brut = texte.strip()
    if brut.endswith(("Z", "z")):
        brut = brut[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(brut)
    except ValueError:
        return None
    if moment.tzinfo is None:
        return None
    return moment.astimezone(UTC)


def maintenant(horloge: Callable[[], datetime]) -> datetime:
    """L'heure de l'horloge injectée ; refuse un datetime sans fuseau."""
    moment = horloge()
    if not isinstance(moment, datetime) or moment.tzinfo is None:
        raise ValueError("l'horloge doit rendre un datetime UTC conscient")
    return moment.astimezone(UTC)
