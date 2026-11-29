"""Les durées et les heures du paquet crise.

Une durée suit la forme du schéma (un nombre et une unité : s, min, h, j, sem, mois, an, ans).
Pour une durée fixe, un mois vaut 30 jours et un an 365 ; pour une échéance légale, `mois` et
`an` sont du calendrier (même jour, le dernier du mois s'il manque, même heure).
"""

from __future__ import annotations

import calendar
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

UTC = timezone.utc

_UNITES = {
    "s": 1, "min": 60, "h": 3600, "j": 86400, "sem": 7 * 86400,
    "mois": 30 * 86400, "an": 365 * 86400, "ans": 365 * 86400,
}  # fmt: skip
_DUREE = re.compile(r"^([0-9]+)(s|min|h|j|sem|mois|an|ans)$")


def decouper(texte: Any) -> tuple[int, str]:
    """« 72h » rend (72, "h") ; lève ValueError hors de la forme."""
    m = _DUREE.match(str(texte).strip())
    if not m:
        raise ValueError(f"durée illisible : {texte!r}")
    return int(m.group(1)), m.group(2)


def duree(texte: Any) -> timedelta:
    """La durée fixe : un mois vaut 30 jours, un an 365."""
    nombre, unite = decouper(texte)
    return timedelta(seconds=nombre * _UNITES[unite])


def _ajouter_mois(depart: datetime, mois: int) -> datetime:
    total = depart.year * 12 + (depart.month - 1) + mois
    annee, m0 = divmod(total, 12)
    mois_cible = m0 + 1
    jour = min(depart.day, calendar.monthrange(annee, mois_cible)[1])
    return depart.replace(year=annee, month=mois_cible, day=jour)


def ajouter(depart: datetime, jalon: Any) -> datetime:
    """`depart + jalon`, les mois et les ans au calendrier."""
    nombre, unite = decouper(jalon)
    if unite == "mois":
        return _ajouter_mois(depart, nombre)
    if unite in ("an", "ans"):
        return _ajouter_mois(depart, 12 * nombre)
    return depart + timedelta(seconds=nombre * _UNITES[unite])


def iso(moment: datetime) -> str:
    """ISO 8601 UTC, suffixe Z, à la seconde ; refuse un datetime sans fuseau."""
    if moment.tzinfo is None:
        raise ValueError("un datetime sans fuseau n'a pas d'heure UTC sûre")
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_iso(texte: Any) -> datetime | None:
    """Relit un ISO 8601 à fuseau, en UTC ; None s'il est absent, illisible ou sans fuseau."""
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
    """L'heure de l'horloge injectée, en UTC ; refuse un datetime sans fuseau."""
    moment = horloge()
    if not isinstance(moment, datetime) or moment.tzinfo is None:
        raise ValueError("l'horloge doit rendre un datetime UTC conscient")
    return moment.astimezone(UTC)
