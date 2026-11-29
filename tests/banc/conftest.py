"""Montages communs des tests du banc : de vrais dossiers, de vrais fichiers, un vrai git."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def reglages_isoles(tmp_path, monkeypatch):
    """Aucun empire.yaml du poste ni du dépôt ne doit peser sur un test."""
    vide = tmp_path / "reglages-vides.yaml"
    vide.write_text("{}\n", encoding="utf-8")
    monkeypatch.setenv("EMPIRE_CONFIG", str(vide))
    monkeypatch.chdir(tmp_path)


@pytest.fixture
def banc_cache(tmp_path) -> Path:
    racine = tmp_path / "Empire" / "Banc-secret"
    racine.mkdir(parents=True)
    racine.chmod(0o700)
    return racine


def git_init(dossier: Path) -> None:
    dossier.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(dossier)], check=True)


def ecrire(chemin: Path, texte: str) -> Path:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(texte, encoding="utf-8")
    return chemin
