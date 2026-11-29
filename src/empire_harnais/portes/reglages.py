"""Les réglages des portes : empire.yaml d'abord, puis les défauts du module (defauts.yaml)."""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

ICI = Path(__file__).resolve().parent
# Attente sur une base de Hermes verrouillée (kanban.db, state.db), clé du socle partagée avec
# le flux, l'observateur et l'irréversible (docs/INTERFACES.md, § 2).
CLE_DELAI = "bases.attente_verrou_ms"
DELAI_REPLI_MS = config.du_socle(CLE_DELAI)


@functools.cache
def defauts() -> dict[str, Any]:
    """Les valeurs par défaut du module, lues une fois."""
    with open(ICI / "defauts.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def lire(reglages: dict[str, Any] | None, cle: str) -> Any:
    """La valeur de `cle` posée par l'utilisateur, sinon le défaut du module."""
    defaut = config.valeur(defauts(), cle, None)
    return config.valeur(reglages or {}, cle, defaut)


def outils(reglages: dict[str, Any] | None, porte: str) -> frozenset[str]:
    """Les outils jugés par une porte (`portes.cloture`, `portes.commandes`...)."""
    return frozenset(str(o) for o in lire(reglages, f"portes.{porte}") or ())


def delai_ms(reglages: dict[str, Any] | None) -> int:
    valeur = config.valeur(reglages or {}, CLE_DELAI, DELAI_REPLI_MS)
    return int(valeur) if isinstance(valeur, int) and valeur >= 0 else DELAI_REPLI_MS
