"""Le cadre de chaque test de C6 : ni réseau, ni réglages réels, ni dossier personnel réel."""

from __future__ import annotations

import os
import socket

import pytest


def _reseau_interdit(*_args, **_kwargs):
    raise AssertionError("réseau interdit dans les tests de C6")


@pytest.fixture(autouse=True)
def cadre(monkeypatch, tmp_path):
    monkeypatch.delenv("EMPIRE_CONFIG", raising=False)
    for nom in [n for n in os.environ if n.startswith("HERMES_")]:
        monkeypatch.delenv(nom)
    maison = tmp_path / "maison"
    maison.mkdir()
    monkeypatch.setenv("HOME", str(maison))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(socket, "getaddrinfo", _reseau_interdit)
    monkeypatch.setattr(socket, "create_connection", _reseau_interdit)
    monkeypatch.setattr(socket.socket, "connect", _reseau_interdit)
    monkeypatch.setattr(socket.socket, "connect_ex", _reseau_interdit)
