"""Les réglages du patron : empire.yaml d'abord, puis les défauts du module.

Les réglages se chargent par `config.charger` (règle 3 du chargeur : sans fichier aux lieux par
défaut, les défauts ; un fichier nommé absent lève). `lire` garde les défauts du module pour
l'API du patron appelée avec des réglages partiels (`verifier_sortie(..., reglages={...})`).
"""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

ICI = Path(__file__).resolve().parent


@functools.cache
def defauts() -> dict[str, Any]:
    """Les valeurs par défaut du module (defauts.yaml), lues une fois."""
    with open(ICI / "defauts.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def fusion(base: dict[str, Any], dessus: dict[str, Any]) -> dict[str, Any]:
    """Fusion profonde sans mutation : `dessus` gagne, les listes se remplacent."""
    resultat = dict(base)
    for cle, valeur in dessus.items():
        if isinstance(valeur, dict) and isinstance(resultat.get(cle), dict):
            resultat[cle] = fusion(resultat[cle], valeur)
        else:
            resultat[cle] = valeur
    return resultat


def lire(reglages: dict[str, Any] | None, cle: str) -> Any:
    """Valeur de `cle` : celle de l'utilisateur si elle est posée, sinon le défaut du module.

    Un dictionnaire partiel de l'utilisateur se fusionne sur le défaut : changer un seuil
    ne fait pas disparaître les autres.
    """
    defaut = config.valeur(defauts(), cle, None)
    if not reglages:
        return defaut
    valeur = config.valeur(reglages, cle, defaut)
    if isinstance(valeur, dict) and isinstance(defaut, dict):
        return fusion(defaut, valeur)
    return valeur
