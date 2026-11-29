"""Le `config.yaml` d'un profil, lu puis réécrit par le harnais lui-même (relève et création).

Deux tables s'y posent ainsi, jamais par `config set` ni dans un `.env` : `terminal:`
(releve/terminal.py, Hermes recopierait `terminal.*` dans le `.env` par `config set`,
hermes_cli/config.py:3510-3513) et `approvals.deny` (releve/approbations.py). Les autres clés du
fichier restent telles quelles. Aucune valeur n'est recopiée dans un message.
"""

from __future__ import annotations

import copy
from typing import Any

import yaml


class ConfigIllisible(ValueError):
    """Le `config.yaml` du profil n'est pas une table YAML."""


def charger(existant: bytes | None) -> dict[str, Any]:
    """La table du `config.yaml` d'avant ; un fichier absent ou vide vaut une table vide."""
    try:
        donnees = yaml.safe_load(existant.decode("utf-8")) if existant else None
    except (UnicodeDecodeError, yaml.YAMLError):
        raise ConfigIllisible("config.yaml : illisible, YAML attendu") from None
    if donnees is None:
        return {}
    if not isinstance(donnees, dict):
        raise ConfigIllisible("config.yaml : une table est attendue")
    return donnees


def octets(donnees: dict[str, Any]) -> bytes:
    texte = yaml.safe_dump(donnees, allow_unicode=True, sort_keys=False)
    return texte.encode("utf-8")


def avec_terminal(donnees: dict[str, Any], table: dict[str, Any]) -> dict[str, Any]:
    """Une copie où `terminal:` est fusionné : les clés de la table l'emportent, les autres clés
    du terminal restent."""
    sortie = copy.deepcopy(donnees)
    ancien = sortie.get("terminal")
    sortie["terminal"] = {**(ancien if isinstance(ancien, dict) else {}), **table}
    return sortie


def deny_en_place(donnees: dict[str, Any]) -> Any:
    """`approvals.deny` tel qu'il est posé, `None` s'il ne l'est pas."""
    approbations = donnees.get("approvals")
    return approbations.get("deny") if isinstance(approbations, dict) else None


def avec_deny(donnees: dict[str, Any], deny: list[str]) -> dict[str, Any]:
    """Une copie où `approvals.deny` vaut `deny` ; les autres clés de `approvals` restent."""
    sortie = copy.deepcopy(donnees)
    ancien = sortie.get("approvals")
    sortie["approvals"] = {
        **(ancien if isinstance(ancien, dict) else {}),
        "deny": list(deny),
    }
    return sortie
