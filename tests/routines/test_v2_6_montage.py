"""V2-6, les aides des tests du long cours et du suivi (aucun test ici).

Spécification : [source privée]. Les modules sont
importés à l'appel (`charger`) : tant qu'un module manque, chaque test qui l'emploie échoue seul,
avec son nom. Les boards sont bâtis sous tmp_path par le montage `scene` des routines ; le flux
est écrit par son écrivain réel ; l'exécutant des commandes est une doublure.
"""

from __future__ import annotations

import importlib
import json
import sqlite3
from contextlib import closing
from typing import Any

import pytest

from empire_harnais import config
from empire_harnais.flux.ecrire import ecrire
from empire_harnais.routines.tableau import lire_board

PREFIXE = ["hermes", "-p", "default", "kanban", "--board"]
TS = "2026-11-01T12:00:00+00:00"


def charger(nom: str):
    """Le module nommé ; un échec nommé s'il n'existe pas encore."""
    try:
        return importlib.import_module(nom)
    except ModuleNotFoundError as e:
        pytest.fail(f"module absent : {e.name} (V2-6 n'est pas encore construit)")


class Doublure:
    """L'exécutant : note chaque argv ; `create` rend une carte neuve en JSON, à `id`."""

    def __init__(self, echecs: dict[str, int] | None = None, sortie_create=None):
        self.appels: list[list[str]] = []
        self.echecs = dict(echecs or {})
        self.sortie_create = sortie_create
        self.neuves = 0

    def __call__(self, argv):
        self.appels.append(list(argv))
        verbe = verbe_de(argv)
        code = self.echecs.get(verbe, 0)
        if code:
            return code, ""
        if verbe == "create":
            if self.sortie_create is not None:
                return 0, self.sortie_create
            self.neuves += 1
            return 0, json.dumps({"id": f"t_neuve{self.neuves}", "status": "ready"})
        return 0, "ok"

    def verbes(self) -> list[str]:
        return [verbe_de(a) for a in self.appels]


def interdit(argv):
    raise AssertionError(f"commande lancée alors qu'aucune n'est permise : {argv}")


def verbe_de(argv) -> str:
    argv = list(argv)
    return argv[argv.index("--board") + 2]


def board_de(argv) -> str:
    argv = list(argv)
    return argv[argv.index("--board") + 1]


def apres(argv, option: str) -> str:
    argv = list(argv)
    return argv[argv.index(option) + 1]


def flux(scene, *lignes: dict[str, Any]) -> None:
    """Écrit des lignes au flux de la scène, par l'écrivain réel."""
    for ligne in lignes:
        evenement = {"ts": TS, **ligne}
        ecrire(evenement, scene.reglages)


def compactions(scene, carte: str, n: int, sorte: str = "summarize", board=None):
    for _ in range(n):
        ligne = {"type": "compaction", "source": "carnet", "carte": carte}
        ligne["statut"] = sorte
        if board is not None:
            ligne["board"] = board
        flux(scene, ligne)


def appel(scene, carte: str, tokens: int, board=None):
    ligne = {
        "type": "appel_modele",
        "source": "observateur",
        "carte": carte,
        "tokens_entree": tokens,
    }
    if board is not None:
        ligne["board"] = board
    flux(scene, ligne)


def refus_porte(scene, carte: str, porte: str, board=None):
    ligne = {
        "type": "porte",
        "statut": "bloque",
        "source": "pre_tool_call",
        "carte": carte,
        "porte": porte,
        "outil": "kanban_complete",
    }
    if board is not None:
        ligne["board"] = board
    flux(scene, ligne)


def poser_statut(t, carte: str, nouveau: str) -> None:
    """Ce que Hermes aurait fait de la carte : son statut changé."""
    with closing(sqlite3.connect(t.chemin)) as con:
        con.execute("UPDATE tasks SET status = ? WHERE id = ?", (nouveau, carte))
        con.commit()


def lus_de(reglages, boards=("default",), campagne=()):
    """La liste `(Board, est de campagne)` que le suivi passe aux modules."""
    rendus = []
    for nom in boards:
        b = lire_board(reglages, nom, depuis=0)
        assert b is not None, f"la base du board {nom} manque"
        rendus.append((b, nom in campagne))
    return rendus


def avec(scene, dessus: dict[str, Any]) -> dict[str, Any]:
    return config.fusionner(scene.reglages, dessus)


def alertes_de(passage) -> list[dict]:
    return list(passage.alertes)


def actes_de(passage) -> list:
    return list(passage.actes)
