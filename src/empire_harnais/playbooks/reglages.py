"""Les réglages du module playbooks : empire.yaml d'abord, defauts.yaml ensuite (INTERFACES § 2).

Les réglages se chargent par `config.charger` (règle 3 du chargeur : sans fichier aux lieux par
défaut, les défauts ; un fichier nommé absent lève). Le profil et la commande hermes sont des
clés du socle, partagées avec d'autres modules : `profils.orchestrateur`, `commandes.hermes`.
"""

from __future__ import annotations

import copy
import functools
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

FICHIER_DEFAUTS = Path(__file__).with_name("defauts.yaml")


@functools.lru_cache(maxsize=1)
def _defauts() -> dict[str, Any]:
    with open(FICHIER_DEFAUTS, encoding="utf-8") as f:
        return (yaml.safe_load(f) or {})["playbooks"]


def lire(reglages: dict[str, Any] | None, cle: str) -> Any:
    """Valeur de `playbooks.<cle>` : celle des réglages, sinon celle de defauts.yaml."""
    defaut = copy.deepcopy(_defauts()[cle])
    return config.valeur(reglages or {}, f"playbooks.{cle}", defaut)


def chemin(reglages: dict[str, Any] | None, cle: str, defaut: str) -> Path:
    """Un chemin pointé hors du module (`chemins.empire`…), tilde développé."""
    return Path(str(config.valeur(reglages or {}, cle, defaut))).expanduser()


def profil(reglages: dict[str, Any] | None) -> str:
    """Le profil nommé (-p) dans chaque commande Hermes : l'orchestrateur, clé du socle."""
    cle = "profils.orchestrateur"
    return str(config.valeur(reglages or {}, cle, config.du_socle(cle)))


def commande_hermes(reglages: dict[str, Any] | None) -> list[str]:
    """La commande hermes lancée par --executer, clé du socle (vide : refusée et nommée)."""
    return config.commande_hermes(reglages or {})
