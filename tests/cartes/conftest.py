"""Le poste des tests de `empire cartes` (M3) : rien ne se lance, rien ne sort du dossier du test.

M3-1 : « Avec `subprocess.Popen` et `socket.socket` remplacés par une fonction qui lève, chaque
cas des critères passe. » Ce montage, posé sur chaque test du dossier, les remplace, et rend
`hermes_cli` impossible à importer (aucun import de `hermes_cli`). `EMPIRE_CONFIG` vise un
fichier absent et le dossier courant est celui du test : seul `--config` donne les réglages,
sauf au test qui joue l'ordre de `config.charger`.
"""

from __future__ import annotations

import socket
import subprocess
import sys
from pathlib import Path

import pytest

from .aides import ecrire_config


class LancementInterdit(AssertionError):
    """Un sous-processus ou une connexion tentés par le code sous test."""


def _interdit(nom: str):
    def lever(*_args, **_kwargs):
        raise LancementInterdit(f"{nom} appelé : M3 ne lance rien (M3-1)")

    return lever


@pytest.fixture(autouse=True)
def poste_isole(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "aucun-empire.yaml"))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(subprocess, "Popen", _interdit("subprocess.Popen"))
    monkeypatch.setattr(socket, "socket", _interdit("socket.socket"))
    monkeypatch.setitem(sys.modules, "hermes_cli", None)


@pytest.fixture
def config_essai(tmp_path: Path) -> Path:
    """Les réglages du test : l'exemple, chemins sous `tmp_path`, `profils.controleur` d'essai."""
    return ecrire_config(tmp_path)
