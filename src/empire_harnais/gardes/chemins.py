"""Les chemins qu'écrit un appel de `write_file` ou de `patch`, et leur place sous l'espace (V22-6)."""

from __future__ import annotations

import os
import re
from typing import Any

V4A = (
    re.compile(r"^\s*\*\*\*\s*(?:Update|Add|Delete)\s+File:\s*(.+?)\s*$"),
    re.compile(r"^\s*\*\*\*\s*Move\s+File:\s*(.+?)\s*->\s*(.+?)\s*$"),
)


def chemins_ecrits(outil: str, args: dict[str, Any]) -> list[Any]:
    """Les chemins que l'appel écrit : `path`, et pour `patch` ceux des en-têtes V4A.

    Un `write_file` ou un `patch` dont aucun chemin ne se lit rend `[None]` : le doute.
    """
    trouves: list[Any] = []
    if args.get("path") is not None:
        trouves.append(args["path"])
    texte = args.get("patch")
    if outil == "patch" and isinstance(texte, str):
        for ligne in texte.splitlines():
            for motif in V4A:
                m = motif.match(ligne)
                if m:
                    trouves.extend(m.groups())
    return trouves or [None]


def sous_l_espace(chemin: Any, espace: str, ancre: str | None) -> bool:
    """Le chemin, résolu (liens et `..`), est-il sous l'espace résolu ? Doute : non."""
    if not isinstance(chemin, str) or not chemin.strip():
        return False
    try:
        racine = os.path.realpath(espace)
        p = os.path.expanduser(chemin)
        if not os.path.isabs(p):
            base = ancre if ancre and os.path.isabs(ancre) else espace
            p = os.path.join(base, p)
        cible = os.path.realpath(p)
        return os.path.commonpath([cible, racine]) == racine
    except (ValueError, OSError):
        return False
