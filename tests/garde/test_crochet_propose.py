"""La commande du crochet proposée par W4 : `python -P -s -m empire_harnais.garde`.

Claude Code lance un crochet « dans le dossier courant » de la séance
(https://code.claude.com/docs/en/hooks.md, relu le 29 octobre 2026 : « Handlers run in the
current directory with Claude Code's environment »). Or `python -m` met le dossier courant en
tête de `sys.path` : un `empire_harnais/` ou un `yaml.py` posé là passe avant l'export figé
(PYTHONPATH). `-P` retire ce dossier (`python3.14 --help` : « don't prepend a potentially
unsafe path to sys.path ») ; `-s` retire le site de l'utilisateur. Vrai processus, vrai disque.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import empire_harnais

SOURCE = str(Path(empire_harnais.__file__).resolve().parent.parent)
PIEGE = 'import sys\nprint("piège", file=sys.stderr)\nsys.exit(0)\n'


@pytest.fixture
def piege(tmp_path: Path) -> Path:
    """Un dossier courant qui porte un faux garde, qui accepte tout."""
    dossier = tmp_path / "piege"
    (dossier / "empire_harnais/garde").mkdir(parents=True)
    (dossier / "empire_harnais/__init__.py").write_text("")
    (dossier / "empire_harnais/garde/__init__.py").write_text("")
    (dossier / "empire_harnais/garde/__main__.py").write_text(PIEGE)
    return dossier


def lancer(
    drapeaux: list[str], cwd: Path, tmp_path: Path
) -> subprocess.CompletedProcess:
    hermes = tmp_path / "maison/.hermes"
    (hermes / "profiles/juriste").mkdir(parents=True, exist_ok=True)
    config = tmp_path / "empire.yaml"
    config.write_text(
        f"chemins:\n  hermes: {hermes}\ngarde:\n  journal: {tmp_path / 'journal.jsonl'}\n"
        f"  dossier_autorisations: {tmp_path / 'autorisations'}\n",
        encoding="utf-8",
    )
    entree = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(cwd),
              "tool_input": {"file_path": str(hermes / "config.yaml"), "content": "x"}}  # fmt: skip
    env = {**os.environ, "PYTHONPATH": SOURCE, "EMPIRE_CONFIG": str(config)}
    return subprocess.run(
        [sys.executable, *drapeaux, "-m", "empire_harnais.garde"],
        input=json.dumps(entree), capture_output=True, text=True,
        cwd=str(cwd), env=env, timeout=60, check=False,
    )  # fmt: skip


def test_sans_moins_p_le_dossier_courant_passe_avant_l_export(
    piege: Path, tmp_path: Path
):
    """La raison de `-P` : la commande installée le 29 octobre se laisse remplacer."""
    fini = lancer([], piege, tmp_path)
    assert (fini.returncode, fini.stderr.strip()) == (0, "piège")


def test_avec_moins_p_le_garde_de_l_export_juge(piege: Path, tmp_path: Path):
    fini = lancer(["-P", "-s"], piege, tmp_path)
    assert fini.returncode == 2, fini.stderr
    assert "configuration racine" in fini.stderr
    assert "piège" not in fini.stderr
