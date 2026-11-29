"""Ce que le dos du plugin appelle : réglages, instantané, source, demande (A1-14)."""

from __future__ import annotations

from empire_harnais import config

from . import demande as _demande
from . import page, sources


def reglages(chemin=None) -> dict:
    return config.charger(chemin)


def instantane() -> dict:
    """Le document de la page d'A2, tiré de l'instantané d'A1 (`page.document`)."""
    return page.document(reglages())


def source(nom: str):
    return sources.instantane(reglages())["sources"].get(nom)


def demande(corps) -> dict:
    return _demande.creer(reglages(), corps)
