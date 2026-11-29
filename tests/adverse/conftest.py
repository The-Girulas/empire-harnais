"""Le poste des tests du paquet R (la revue adverse, R36) : rien ne se lance, rien ne sort.

R-11 : aucun sous-processus, aucune connexion, aucun import de `hermes_cli`. Ce montage, posé sur
chaque test du dossier, remplace `subprocess.Popen` et `socket.socket` par une fonction qui lève,
rend `hermes_cli` impossible à importer, vise par `EMPIRE_CONFIG` un fichier absent et pose le
dossier courant sous `tmp_path`.
"""

from __future__ import annotations

import socket
import subprocess
import sys
from pathlib import Path

import pytest


class LancementInterdit(AssertionError):
    """Un sous-processus ou une connexion tentés par le code sous test."""


def _interdit(nom: str):
    def lever(*_args, **_kwargs):
        raise LancementInterdit(f"{nom} appelé : le paquet R ne lance rien (R-11)")

    return lever


@pytest.fixture(autouse=True)
def poste_isole(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMPIRE_CONFIG", str(tmp_path / "aucun-empire.yaml"))
    for nom in (
        "HERMES_KANBAN_DB",
        "HERMES_KANBAN_TASK",
        "HERMES_KANBAN_BOARD",
        "HERMES_HOME",
    ):
        monkeypatch.delenv(nom, raising=False)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(subprocess, "Popen", _interdit("subprocess.Popen"))
    monkeypatch.setattr(socket, "socket", _interdit("socket.socket"))
    monkeypatch.setitem(sys.modules, "hermes_cli", None)
