"""Les chemins qu'écrit un appel d'outil de fichiers, leur résolution et leur place sous la racine
de Hermes.

Les chemins écrits : `args["path"]` s'il est posé, et chaque chemin des en-têtes d'un patch V4A
(`*** Update|Add|Delete File: c`, `*** Move File: a -> b`). La résolution développe `~`, ancre un
chemin relatif sur `TERMINAL_CWD` (s'il est absolu) ou sur le dossier courant, puis suit les liens
et les `..`. La comparaison se fait sans casse (le disque du Mac l'est).
"""

from __future__ import annotations

import fnmatch
import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

CWD = "TERMINAL_CWD"

# Les en-têtes de Hermes (tools/file_tools.py), sans que `\s` franchisse la fin de ligne.
_SIMPLE = re.compile(
    r"^\*\*\*[^\S\n]*(?:Update|Add|Delete)[^\S\n]+File:[^\S\n]*(.+)$", re.MULTILINE
)
_MOVE = re.compile(
    r"^\*\*\*[^\S\n]*Move[^\S\n]+File:[^\S\n]*(.+?)[^\S\n]*->[^\S\n]*(.+)$",
    re.MULTILINE,
)


class Doute(Exception):
    """Un chemin illisible, absent ou qui ne se résout pas : le doute vaut refus."""


def chemins_ecrits(args: Mapping[str, Any]) -> list[Any]:
    """Les chemins que l'appel écrit, tels que posés (un `path` posé mais faux reste dans la
    liste, la résolution le refuse). Liste vide : aucun chemin."""
    trouves: list[Any] = []
    if "path" in args:
        trouves.append(args["path"])
    patch = args.get("patch")
    if isinstance(patch, str):
        trouves += [m.group(1) for m in _SIMPLE.finditer(patch)]
        for m in _MOVE.finditer(patch):
            trouves += [m.group(1), m.group(2)]
    return trouves


def _ancre(environ: Any) -> str:
    try:
        cwd = environ.get(CWD)
    except Exception as e:  # noqa: BLE001 : un environnement illisible vaut le doute
        raise Doute("environnement illisible") from e
    if isinstance(cwd, str) and os.path.isabs(os.path.expanduser(cwd)):
        return os.path.expanduser(cwd)
    try:
        return os.getcwd()
    except OSError as e:
        raise Doute("dossier courant illisible") from e


def resoudre(chemin: Any, environ: Any) -> str:
    """Le chemin réel et absolu ; `Doute` s'il n'est pas un texte plein ou ne se résout pas."""
    if not isinstance(chemin, str) or not chemin.strip() or "\x00" in chemin:
        raise Doute("chemin absent ou illisible")
    c = os.path.expanduser(chemin.strip())
    if not os.path.isabs(c):
        c = os.path.join(_ancre(environ), c)
    try:
        return os.path.realpath(c)
    except (ValueError, OSError) as e:
        raise Doute("chemin qui ne se résout pas") from e


def racine_reelle(valeur: Any) -> str | None:
    """La racine de Hermes résolue, ou None si la valeur n'est pas un texte plein."""
    if not isinstance(valeur, str) or not valeur.strip():
        return None
    try:
        return os.path.realpath(os.path.expanduser(valeur.strip()))
    except (ValueError, OSError):
        return None


def _relatif(chemin: str, racine: str) -> list[str] | None:
    """Les composants de `chemin` sous `racine` (sans casse), ou None s'il est dehors."""
    c, r = chemin.lower(), racine.lower().rstrip("/")
    if c == r:
        return []
    if not c.startswith(r + "/"):
        return None
    return [p for p in c[len(r) + 1 :].split("/") if p]


def _excepte(composants: Sequence[str], motifs: Sequence[str]) -> bool:
    for motif in motifs:
        parts = [p for p in motif.lower().split("/") if p]
        if (
            parts
            and len(composants) > len(parts)
            and all(fnmatch.fnmatchcase(c, p) for c, p in zip(composants, parts))
        ):
            return True
    return False


def sous_la_racine(chemin: str, racine: str, exceptions: Sequence[str]) -> bool:
    """Vrai si `chemin` (résolu) est la racine ou dessous, hors des exceptions."""
    composants = _relatif(chemin, racine)
    return composants is not None and not _excepte(composants, exceptions)
