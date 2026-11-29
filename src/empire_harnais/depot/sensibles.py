"""La nature d'un chemin de l'installation : secret, base, journal, session ou mémoire.

Indépendante des règles git : elle sert de seconde garde au commit (un chemin sensible indexé
est refusé, quelle que soit la règle qui l'a laissé passer) et de juge au test de complétude.
Les motifs (depot.sensibles) suivent trois formes : sans / (chaque nom du chemin), a/b (une
suite de noms, à toute profondeur), /a (depuis la racine du profil). La casse est ignorée :
le disque de macOS l'ignore aussi (hermes_cli/profiles.py:200-206).
"""

from __future__ import annotations

from fnmatch import fnmatchcase
from typing import Any

from empire_harnais.depot import reglages as rg

NATURES = ("secret", "base", "journal", "session", "memoire")


def relatif_au_profil(parties: list[str]) -> list[str]:
    """Le chemin depuis la racine de son profil : profiles/<nom>/… perd ses deux premiers noms."""
    if len(parties) >= 2 and parties[0] == "profiles":
        return parties[2:]
    return parties


def _suite(motif: list[str], noms: list[str]) -> bool:
    return len(noms) >= len(motif) and all(
        fnmatchcase(n, m) for n, m in zip(noms, motif, strict=False)
    )


def correspond(motif: str, parties: list[str]) -> bool:
    m = motif.casefold()
    noms = [p.casefold() for p in parties]
    if m.startswith("/"):
        return _suite(m.strip("/").split("/"), relatif_au_profil(noms))
    if "/" in m.strip("/"):
        suite = m.strip("/").split("/")
        return any(_suite(suite, noms[i:]) for i in range(len(noms)))
    return any(fnmatchcase(n, m.strip("/")) for n in noms)


def nature(chemin: str, reglages: dict[str, Any]) -> str | None:
    """La première nature dont un motif vise ce chemin (relatif à la racine de Hermes), ou None."""
    parties = [p for p in chemin.replace("\\", "/").split("/") if p and p != "."]
    motifs = rg.v(reglages, "sensibles")
    for sorte in NATURES:
        if any(correspond(m, parties) for m in motifs.get(sorte) or []):
            return sorte
    return None
