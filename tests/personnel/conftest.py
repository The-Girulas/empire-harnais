"""Le dossier `Prive/` d'un test : temporaire, créé d'avance, jamais celui de l'instance."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """Le dossier que `chemins.personnel` désigne pour ce test."""
    chemin = tmp_path / "Prive"
    chemin.mkdir()
    return chemin
