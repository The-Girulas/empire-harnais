"""Ce que partagent les parties du module : le refus, les marqueurs, la comparaison des noms."""

from __future__ import annotations

import re
from typing import Any


class Refus(ValueError):
    """Un refus nommé : code 1 à la commande."""


TETE = 2000
SENSIBLE = re.compile(r"\[sensible:([A-Za-z0-9_]+)\]")
MARQUE = re.compile(
    r"^\s*(?:[-*]\s+)?\[(objection|levee|reponse):([A-Za-z0-9_-]{1,32})\][ \t]*(.*)$"
)
DOSSIER = "[adverse:dossier]"


def norme(nom: Any) -> str | None:
    if not isinstance(nom, str) or not nom.strip():
        return None
    return nom.strip().lower()


def charge(evenement: dict) -> dict:
    valeur = evenement.get("payload")
    return valeur if isinstance(valeur, dict) else {}
