"""Les lectures de V2-6 : une base de board lue par copie, et le flux ligne à ligne.

Une base de Hermes ne s'ouvre jamais en place : sa `kanban.db` et son `-wal` sont recopiés dans
un dossier temporaire privé, sans `-shm`, et c'est la copie qui s'ouvre en `mode=ro`
(`cartes.commun.ouvrir_copie`, mesure du 12/11). Le flux se lit en entier, dans l'ordre des noms
de fichier puis des lignes ; une ligne ou un fichier illisible est passé.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.kanban import chemin_board


@contextmanager
def ouvrir(reglages: dict[str, Any], board: str) -> Iterator[sqlite3.Connection | None]:
    """La copie, en lecture seule, de la base du board ; None si la base n'existe pas."""
    source = chemin_board(rg.dossier_hermes(reglages), board)
    if not source.is_file():
        yield None
        return
    attente = rg.attente_verrou_ms(reglages)
    with tempfile.TemporaryDirectory(prefix="empire-routines-") as dossier:
        privee = Path(dossier) / source.name
        shutil.copyfile(source, privee)
        for suffixe in ("-wal", "-journal"):
            voisin = source.with_name(source.name + suffixe)
            if voisin.is_file():
                shutil.copyfile(voisin, privee.with_name(privee.name + suffixe))
        uri = f"{privee.resolve().as_uri()}?mode=ro"
        con = sqlite3.connect(uri, uri=True, timeout=max(int(attente), 0) / 1000)
        try:
            yield con
        finally:
            con.close()


def assignes(reglages: dict[str, Any], board: str) -> dict[str, str | None]:
    """carte -> assigné, lu de la copie de la base du board."""
    with ouvrir(reglages, board) as con:
        if con is None:
            return {}
        return {str(i): a for i, a in con.execute("SELECT id, assignee FROM tasks")}


def lignes_du_flux(reglages: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """Les lignes JSON de tous les `*.jsonl` du flux ; jamais d'exception."""
    dossier = rg.dossier_flux(reglages)
    try:
        fichiers = sorted(dossier.glob("*.jsonl"))
    except OSError:
        return
    for fichier in fichiers:
        try:
            texte = fichier.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for brute in texte.splitlines():
            try:
                ligne = json.loads(brute)
            except ValueError:
                continue
            if isinstance(ligne, dict):
                yield ligne


def de_la_carte(ligne: dict[str, Any], cartes: dict[str, str]) -> str | None:
    """La carte de la ligne si elle est de celles qu'on juge (même board si la ligne en pose
    un), sinon None."""
    carte = ligne.get("carte")
    if not isinstance(carte, str) or carte not in cartes:
        return None
    if ligne.get("board") not in (None, cartes[carte]):
        return None
    return carte
