"""Les montages des tests de C13 (spécification : [source privée]
spec.md). Le module de la Poste est importé à l'appel : tant qu'il manque, chaque test le dit."""

from __future__ import annotations

import importlib

import pytest

from .aides_c13 import InstancePoste


@pytest.fixture
def poste(tmp_path) -> InstancePoste:
    """Une Poste d'essai, foyer `poste`, sans boîte."""
    return InstancePoste(tmp_path)


@pytest.fixture
def module_poste():
    """Le module de la Poste, `empire_harnais.poste`."""
    return importlib.import_module("empire_harnais.poste")
