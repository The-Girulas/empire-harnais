"""Le gabarit du carnet : le carnet vide à remplir, et son texte YAML."""

from __future__ import annotations

from typing import Any

import yaml

from .forme import VERSION

ENTETE = (
    "# Carnet de marche d'une carte : un fichier JSON par carte, réécrit à chaque pas.\n"
    "# Le gabarit est vide : `empire carnet controler` le refuse tant qu'il n'est pas rempli.\n"
    "# Les journaux (progression, surprises, decisions, resultats) ne font que s'allonger.\n"
    "# Un fait vérifié porte sa preuve ; un fait rapporté porte son origine et reste une hypothèse.\n"
)


def gabarit() -> dict[str, Any]:
    """Le carnet vide, avec les clés de la forme et dans leur ordre."""
    return {
        "version": VERSION,
        "carte": "",
        "niveau": "",
        "objectif": "",
        "criteres": [],
        "statut": {
            "etat": "",
            "etape": 0,
            "resume": "",
            "prochaine_action": "",
            "attend": None,
            "maj": "",
        },
        "prise_de_poste": {"lire": [], "verifier": [], "etat_connu": ""},
        "progression": [],
        "surprises": [],
        "decisions": [],
        "resultats": [],
        "faits": [],
    }


def texte() -> str:
    """Le texte du gabarit : un en-tête de commentaires, puis le YAML de `gabarit()`."""
    return ENTETE + yaml.safe_dump(gabarit(), sort_keys=False, allow_unicode=True)
