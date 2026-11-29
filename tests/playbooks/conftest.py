"""Outils communs des tests du module playbooks."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

RACINE_DEPOT = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE_DEPOT / "exemples" / "playbooks" / "exemple.yaml"
RACINE_HERMES = Path("~/.hermes").expanduser()
PROFILS = frozenset({"default", "general", "controleur"})

_BASE = {
    "playbook": "essai",
    "version": 1,
    "pilote": "general",
    "parametres": {"periode": {"requis": True}},
    "cartes": [
        {
            "id": "cadrage",
            "etape": 2,
            "titre": "Cadrer {periode}",
            "assignee": "general",
            "porte": "P1",
        },
        {
            "id": "faire",
            "etape": 9,
            "assignee": "general",
            "parents": ["cadrage"],
            "porte": "P6",
        },
        {
            "id": "revue",
            "etape": 10,
            "assignee": "controleur",
            "parents": ["faire"],
            "porte": "P7",
        },
        {
            "id": "remise",
            "etape": 11,
            "assignee": "general",
            "parents": ["revue"],
            "porte": "P8",
            "monarque": True,
        },
    ],
}


def modifie(playbook: dict, carte: str, **champs) -> dict:
    """Rend une copie du playbook où la carte nommée a ces champs ; None retire le champ."""
    neuf = copy.deepcopy(playbook)
    cible = next(c for c in neuf["cartes"] if c["id"] == carte)
    for cle, val in champs.items():
        if val is None:
            cible.pop(cle, None)
        else:
            cible[cle] = val
    return neuf


@pytest.fixture
def base() -> dict:
    """Un playbook valide, neuf à chaque test."""
    return copy.deepcopy(_BASE)


@pytest.fixture(autouse=True)
def hors_worker_kanban(monkeypatch):
    """Les tests tournent hors d'un worker Kanban, même lancés depuis l'un d'eux."""
    from empire_harnais.playbooks.executer import EPINGLES_KANBAN

    for variable in EPINGLES_KANBAN:
        monkeypatch.delenv(variable, raising=False)
