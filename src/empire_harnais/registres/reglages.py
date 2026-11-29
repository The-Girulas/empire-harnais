"""Les réglages des registres : empire.yaml d'abord, puis les défauts du module.

Le chargeur de A1 fusionne déjà `registres/defauts.yaml` sous le fichier de l'utilisateur ;
`lire` refait la fusion avec les défauts du module, pour qu'un appelant qui passe un dict
partiel (ou vide) garde un comportement complet.
"""

from __future__ import annotations

import functools
import os
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

ICI = Path(__file__).resolve().parent


@functools.cache
def _defauts_figes() -> str:
    return (ICI / "defauts.yaml").read_text(encoding="utf-8")


def defauts() -> dict[str, Any]:
    """Les valeurs par défaut du module (une copie neuve à chaque appel)."""
    return yaml.safe_load(_defauts_figes()) or {}


def charger(chemin: str | os.PathLike | None = None) -> dict[str, Any]:
    """Charge et valide empire.yaml par le chargeur du harnais.

    Sans fichier trouvé par défaut, le chargeur rend les défauts. Un fichier nommé absent
    ou invalide lève : une écriture ne se fait jamais sur des réglages illisibles.
    """
    return config.charger(chemin)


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
    """Valeur de `cle` : celle de l'utilisateur si elle est posée, sinon le défaut du module."""
    defaut = config.valeur(defauts(), cle, None)
    if not reglages:
        return defaut
    valeur = config.valeur(reglages, cle, defaut)
    if isinstance(valeur, dict) and isinstance(defaut, dict):
        return fusion(defaut, valeur)
    return valeur
