"""La traçabilité et le rejeu : R85 (écarts), R95 (le journal unique se rejoue) et R82 (le
paquet limité d'une revue d'intention à froid). Les réglages sont dans `reglages.py` ; le module
ne lance aucun sous-processus, n'ouvre aucun réseau et n'écrit rien sous `chemins.hermes`.
"""

from __future__ import annotations

from .lacunes import ecarts
from .etat import calculer_etat, comparer
from .registre import cite, lire_registre
from .rejeu import rejouer, tenir
from .revue import ROLES, assembler_revue, joindre_reponse, verifier_revue

__all__ = [
    "ROLES",
    "assembler_revue",
    "calculer_etat",
    "cite",
    "comparer",
    "ecarts",
    "joindre_reponse",
    "lire_registre",
    "rejouer",
    "tenir",
    "verifier_revue",
]
