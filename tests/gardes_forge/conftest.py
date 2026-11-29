"""Le poste des tests du paquet V2-10 (la Forge ne touche jamais la config de Hermes).

Le rappel est pur, testé sans Hermes. Ce montage, posé sur chaque test du dossier, remplace
`subprocess.Popen` et `socket.socket` par une fonction qui lève, rend `hermes_cli` impossible à
importer, vise par `EMPIRE_CONFIG` un fichier absent, retire les variables du worker et pose le
dossier courant sous `tmp_path`.
"""

from __future__ import annotations

import socket
import subprocess
import sys

import pytest


class LancementInterdit(AssertionError):
    """Un sous-processus ou une connexion tentés par le code sous test."""


def _interdit(nom: str):
    def lever(*_args, **_kwargs):
        raise LancementInterdit(f"{nom} appelé : le rappel ne lance rien (V210-13)")

    return lever


@pytest.fixture(autouse=True)
def poste_isole(monkeypatch, tmp_path):
    monkeypatch.setattr(subprocess, "Popen", _interdit("subprocess.Popen"))
    monkeypatch.setattr(socket, "socket", _interdit("socket.socket"))
    monkeypatch.setitem(sys.modules, "hermes_cli", None)
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "absent" / "empire.yaml"))
    for nom in ("HERMES_KANBAN_TASK", "HERMES_KANBAN_WORKSPACE", "TERMINAL_CWD"):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.chdir(tmp_path)
    yield
