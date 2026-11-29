"""Les réglages du module : défauts, fragment de schéma, lecture bornée."""

from __future__ import annotations

import copy
from typing import Any

from empire_harnais import config

from .commun import Refus

MOTIFS_CONNUS = ("D3", "irreversible", "zone_dangereuse")
DEFAUTS: dict[str, Any] = {"tours": 2, "motifs": list(MOTIFS_CONNUS)}
FRAGMENT: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "tours": {"type": "integer", "minimum": 1, "maximum": 10},
        "motifs": {
            "type": "array",
            "items": {"type": "string", "enum": list(MOTIFS_CONNUS)},
        },
    },
}


def schema() -> dict[str, Any]:
    s = copy.deepcopy(config.lire_schema())
    s.setdefault("properties", {})
    if "adverse" not in s["properties"]:
        s["properties"]["adverse"] = copy.deepcopy(FRAGMENT)
    return s


def tours(reglages: dict[str, Any]) -> int:
    v = config.valeur(reglages, "adverse.tours", DEFAUTS["tours"])
    if not isinstance(v, int) or isinstance(v, bool) or v < 1:
        raise Refus("adverse.tours : un entier d'au moins 1 attendu")
    return v


def motifs(reglages: dict[str, Any]) -> list[str]:
    v = config.valeur(reglages, "adverse.motifs", DEFAUTS["motifs"])
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise Refus("adverse.motifs : une liste de textes attendue")
    return list(v)


def controleur(reglages: dict[str, Any]) -> str:
    v = config.valeur(reglages, "profils.controleur", None)
    if not isinstance(v, str) or not v.strip():
        raise Refus("profils.controleur : un nom de profil attendu")
    return v


def prefixe_go(reglages: dict[str, Any]) -> str:
    gabarit = str(config.valeur(reglages, "irreversible.marqueur_go", "[go:{classe}]"))
    return gabarit.split("{classe}")[0]
