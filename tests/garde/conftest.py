"""Une installation Hermes factice sur disque (dossiers réels, aucun simulacre de code)."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def hermes(tmp_path: Path) -> Path:
    """Racine Hermes à la v0.22.5 : `default` à la racine, les autres sous `profiles/`."""
    racine = tmp_path / "hermes"
    (racine / "profiles").mkdir(parents=True)
    (racine / "config.yaml").write_text("kanban:\n  auto_decompose: true\n")
    (racine / "SOUL.md").write_text("default\n")
    for nom in ("chasseur", "juriste", "poste", "poste-essai", "veilleur"):
        (racine / "profiles" / nom).mkdir()
        (racine / "profiles" / nom / "config.yaml").write_text("{}\n")
    return racine


@pytest.fixture
def reglages(tmp_path: Path, hermes: Path) -> dict:
    """Réglages du garde pointés sur l'installation factice ; le reste vient des défauts."""
    return {
        "chemins": {"hermes": str(hermes)},
        "garde": {
            "dossier_autorisations": str(tmp_path / "autorisations"),
            "journal": str(tmp_path / "garde" / "journal.jsonl"),
            "dossier_alias": str(tmp_path / "bin"),
        },
    }


@pytest.fixture
def autorisations(tmp_path: Path) -> Path:
    dossier = tmp_path / "autorisations"
    dossier.mkdir()
    return dossier


@pytest.fixture
def garer(hermes: Path):
    """Pose le marqueur que `hermes -p <profil> gateway stop` pose (profiles.py:1124-1125)."""

    def poser(profil: str) -> None:
        (hermes / "profiles" / profil / "gateway.parked").write_text("")

    return poser
