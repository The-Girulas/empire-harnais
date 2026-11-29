"""Montages communs des tests du flux : des réglages réels pointés vers un dossier temporaire."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from empire_harnais import config

from .kanban_synthetique import base_synthetique


def reglages_pour(racine: Path) -> dict:
    """Réglages du module (défauts réels, sans le socle : ses clés gardent leur défaut) avec
    des chemins sous `racine`."""
    (racine / "Empire").mkdir(parents=True, exist_ok=True)
    chemins = {
        "chemins": {
            "empire": str(racine / "Empire"),
            "flux": str(racine / "Empire" / "Flux"),
            "personnel": str(racine / "Prive"),
            "hermes": str(racine / "hermes"),
        },
        "flux": {"kanban": {"curseurs": str(racine / "etat" / "curseurs")}},
    }
    modules, _ = config.defauts_modules()
    return config.fusionner(modules["flux"], chemins)


@pytest.fixture
def reglages(tmp_path: Path) -> dict:
    return reglages_pour(tmp_path)


def lignes_du_flux(reglages: dict) -> list[dict]:
    """Toutes les lignes de tous les fichiers du flux, dans l'ordre des fichiers."""
    dossier = Path(reglages["chemins"]["flux"])
    lignes: list[dict] = []
    for fichier in sorted(dossier.glob("*.jsonl")):
        for brute in fichier.read_text(encoding="utf-8").splitlines():
            lignes.append(json.loads(brute))
    return lignes


def octets_du_flux(reglages: dict) -> bytes:
    dossier = Path(reglages["chemins"]["flux"])
    return b"".join(f.read_bytes() for f in sorted(dossier.glob("*.jsonl")))


@pytest.fixture
def board_synthetique(reglages) -> Path:
    hermes = Path(reglages["chemins"]["hermes"])
    hermes.mkdir(parents=True)
    base_synthetique(hermes / "kanban.db")
    return hermes / "kanban.db"
