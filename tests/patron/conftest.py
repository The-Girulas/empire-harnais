"""Fixtures du patron : un dossier d'essai avec sa carte et un livrable, et les douze sorties valides."""

from __future__ import annotations

from pathlib import Path

import pytest

from .exemples import (
    carte_valide,
    ecrire_md,
    sortie_1,
    sortie_2,
    sortie_3,
    sortie_4,
    sortie_5,
    sortie_6,
    sortie_7,
    sortie_8,
    sortie_9,
    sortie_10,
    sortie_11,
    sortie_12,
)


@pytest.fixture
def dossier(tmp_path: Path) -> Path:
    """Un dossier de campagne d'essai : la carte du brouillard, une fiche sourcée, un livrable."""
    ecrire_md(tmp_path / "map.md", carte_valide())
    (tmp_path / "fiches").mkdir()
    (tmp_path / "fiches" / "essais.md").write_text("# essais\n", encoding="utf-8")
    (tmp_path / "rythme.md").write_text("# rythme\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def sorties(dossier: Path) -> dict[int, dict]:
    """Les douze sorties valides, chemins résolus dans `dossier`."""
    livrable = str(dossier / "rythme.md")
    return {
        1: sortie_1(),
        2: sortie_2(),
        3: sortie_3(),
        4: sortie_4(),
        5: sortie_5(),
        6: sortie_6(),
        7: sortie_7(),
        8: sortie_8(),
        9: sortie_9(livrable),
        10: sortie_10(),
        11: sortie_11(),
        12: sortie_12(),
    }
