"""La lecture du Tableau de Hermes, aux lieux que Hermes donne aux bases, sans rien y écrire.

Une base n'est jamais ouverte là où elle est : en WAL, même en `mode=ro`, SQLite ferait naître
ses fichiers `-wal` et `-shm` à côté d'elle, ou changerait les octets du `-shm` d'une base
vivante (P3-17). Elle se copie, avec ses fichiers `-wal` et `-shm` s'ils existent, dans un
dossier temporaire hors de `chemins.hermes` ; la copie s'ouvre en `mode=ro`, puis s'efface.
La voie est celle de `controle/generaux_echanges.py` (`copier_base`, `base_copiee`).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from empire_harnais.flux import reglages as rg
from empire_harnais.flux.kanban import chemin_board
from empire_harnais.flux.sessions import ouvrir_lecture_seule

# Les fichiers d'une base en WAL : la base, son journal, son index partagé.
SUFFIXES_BASE = ("", "-wal", "-shm")
# Une base qui change pendant sa copie se recopie, autant de fois au plus.
ESSAIS_COPIE = 5
PREFIXE_COPIE = "empire-tracabilite-"


def base_du_board(reglages: dict[str, Any], board: str) -> Path:
    chemin = chemin_board(rg.dossier_hermes(reglages), board)
    if not chemin.is_file():
        raise ValueError(f"board {board} : base introuvable")
    return chemin


def _etat(fichiers: list[Path]) -> tuple:
    """(inode, taille, date) de chaque fichier, None pour un fichier absent."""
    etat = []
    for fichier in fichiers:
        try:
            st = os.stat(fichier)
        except FileNotFoundError:
            etat.append(None)
        else:
            etat.append((st.st_ino, st.st_size, st.st_mtime_ns))
    return tuple(etat)


def copier_base(base: Path, dossier: Path, board: str) -> Path:
    """Copie la base, et ses fichiers `-wal` et `-shm` s'ils existent, dans `dossier` ; rend
    la copie. Les octets seuls sont lus : la base n'est pas ouverte par SQLite."""
    reelle = base.resolve()
    sources = [reelle.with_name(reelle.name + s) for s in SUFFIXES_BASE]
    copie = dossier / "kanban.db"
    cibles = [copie.with_name(copie.name + s) for s in SUFFIXES_BASE]
    for _ in range(ESSAIS_COPIE):
        avant = _etat(sources)
        if avant[0] is None:
            raise ValueError(f"board {board} : base introuvable")
        try:
            for source, cible, present in zip(sources, cibles, avant, strict=True):
                cible.unlink(missing_ok=True)
                if present is not None:
                    shutil.copyfile(source, cible)
        except FileNotFoundError:
            continue  # un -wal retiré pendant la copie : on recopie
        except OSError as erreur:
            raise ValueError(
                f"board {board} : base illisible ({erreur.strerror})"
            ) from erreur
        if _etat(sources) == avant:
            return copie
    raise ValueError(f"board {board} : base illisible (elle change pendant sa copie)")


@contextmanager
def base_copiee(reglages: dict[str, Any], board: str) -> Iterator[sqlite3.Connection]:
    """La copie de la base du board, ouverte en `mode=ro`, dans un dossier temporaire hors de
    `chemins.hermes` ; le dossier et la copie sont effacés à la sortie, même sur une erreur."""
    base = base_du_board(reglages, board)
    hermes = rg.dossier_hermes(reglages).resolve()
    racine = Path(tempfile.gettempdir()).resolve()
    if racine.is_relative_to(hermes):
        raise ValueError(
            f"board {board} : le dossier temporaire {racine} est sous chemins.hermes"
        )
    with tempfile.TemporaryDirectory(prefix=PREFIXE_COPIE, dir=racine) as dossier:
        copie = copier_base(base, Path(dossier), board)
        try:
            con = ouvrir_lecture_seule(copie, rg.attente_verrou_ms(reglages))
        except sqlite3.Error as erreur:
            raise ValueError(f"board {board} : base illisible ({erreur})") from erreur
        with closing(con):
            yield con


def lire(reglages: dict[str, Any], board: str, requete: str) -> list[tuple]:
    """Les rangées d'une requête de lecture sur une copie de la base du board."""
    with base_copiee(reglages, board) as con:
        try:
            return [tuple(r) for r in con.execute(requete).fetchall()]
        except sqlite3.Error as erreur:
            raise ValueError(f"board {board} : base illisible ({erreur})") from erreur
