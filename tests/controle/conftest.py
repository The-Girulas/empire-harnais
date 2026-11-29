"""Fixtures du Contrôleur (A3) : le module, importé à la demande, les réglages de l'exemple et le
banc de la routine. L'import se fait dans une fixture : avant le code, chaque test est rouge
pour la bonne raison (module absent), et la session tourne jusqu'au bout."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

from .aides import Banc, exemple


@pytest.fixture
def controle():
    """Le module `empire_harnais.controle`."""
    return importlib.import_module("empire_harnais.controle")


@pytest.fixture
def reglages() -> dict:
    """L'exemple `empire.yaml`, avec les motifs de secrets du socle."""
    return exemple()


@pytest.fixture
def banc(tmp_path: Path) -> Banc:
    """Le faux `hermes`, la base, la config et les chemins d'état, sous `tmp_path`."""
    return Banc(tmp_path)
