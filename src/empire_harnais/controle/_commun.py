"""Ce que partagent les fonctions du Contrôleur : le refus, la lecture d'une clé, les secrets.

Les réglages arrivent par un dictionnaire (l'exemple `empire.yaml`, ou `config.charger()` dans
la routine). Une clé se lit par son nom pointé entier, en littéral, là où elle sert.
"""

from __future__ import annotations

import re
from typing import Any

from empire_harnais import config

MASQUE = "[masqué]"


class RefusControle(ValueError):
    """Un refus du Contrôleur : le message nomme ce qui est refusé, jamais une valeur secrète."""


def reglage(reglages: dict[str, Any], nom: str) -> Any:
    """La valeur de la clé pointée `nom` ; absente, un refus qui la nomme."""
    try:
        return config.valeur(reglages, nom)
    except KeyError:
        raise RefusControle(f"{nom} absente des réglages") from None


def motifs(reglages: dict[str, Any]) -> list[re.Pattern]:
    """Les motifs de `secrets.motifs`, compilés ; ceux du socle si la clé manque."""
    brut = config.valeur(reglages, "secrets.motifs", config.du_socle("secrets.motifs"))
    try:
        return [re.compile(m) for m in brut]
    except (re.error, TypeError):
        raise RefusControle(
            "secrets.motifs : une liste d'expressions régulières attendue"
        ) from None


def premier_secret(
    valeur: Any, compiles: list[re.Pattern], chemin: str = ""
) -> str | None:
    """Le nom du premier champ dont une chaîne répond à un motif, ou None. Jamais la valeur."""
    if isinstance(valeur, str):
        if any(m.search(valeur) for m in compiles):
            return chemin or "valeur"
        return None
    if isinstance(valeur, dict):
        for cle, sous in valeur.items():
            if isinstance(cle, str) and any(m.search(cle) for m in compiles):
                return f"{chemin or 'paquet'} (une clé)"
            trouve = premier_secret(
                sous, compiles, f"{chemin}.{cle}" if chemin else str(cle)
            )
            if trouve:
                return trouve
        return None
    if isinstance(valeur, (list, tuple)):
        for i, sous in enumerate(valeur):
            trouve = premier_secret(sous, compiles, f"{chemin}[{i}]")
            if trouve:
                return trouve
    return None


def masquer(texte: str, compiles: list[re.Pattern]) -> str:
    """Le texte où chaque chaîne à forme de secret est remplacée par un masque."""
    for motif in compiles:
        texte = motif.sub(MASQUE, texte)
    return texte
