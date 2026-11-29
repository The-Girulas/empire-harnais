"""Aides communes aux tests des réglages : de vrais fichiers YAML dans un dossier temporaire."""

from __future__ import annotations

from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
EXEMPLE = RACINE / "empire.yaml"
DONNEES = Path(__file__).resolve().parent / "donnees"


@pytest.fixture
def ecrire(tmp_path):
    """Écrit un fichier texte sous tmp_path et rend son chemin."""

    def _ecrire(relatif: str, texte: str) -> Path:
        chemin = tmp_path / relatif
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(texte, encoding="utf-8")
        return chemin

    return _ecrire


@pytest.fixture
def modules(tmp_path):
    """Un dossier de modules vide, où chaque test pose ses `<module>/defauts.yaml`."""
    dossier = tmp_path / "modules"
    dossier.mkdir()
    return dossier


@pytest.fixture(autouse=True)
def sans_config_environnement(monkeypatch, tmp_path):
    """Isole chaque test de la configuration réelle de la machine."""
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path / "maison"))
    monkeypatch.chdir(tmp_path)
