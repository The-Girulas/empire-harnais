"""La revue adverse des cartes sensibles (R36)."""

from __future__ import annotations

from .commun import Refus
from .consigne import consigne
from .dossier import dossier
from .etat import etat
from .porte import juger_blocage
from .reglages import DEFAUTS, FRAGMENT, schema

__all__ = [
    "DEFAUTS",
    "FRAGMENT",
    "Refus",
    "consigne",
    "dossier",
    "etat",
    "juger_blocage",
    "schema",
]
