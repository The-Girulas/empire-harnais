"""Les réglages de la garde de la Forge : la table `gardes_forge` fusionnée sur les défauts, puis
validée, et la liste des profils gardés.

Aucun fichier de défauts tant que le schéma partagé n'a pas la clé `gardes_forge` : l'intégration
la pose (`config.defauts_modules` refuserait le fichier sinon). Aucun nom d'instance ici : le
général, le suffixe d'essai et la racine viennent des réglages.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Mapping
from typing import Any

CLE = "gardes_forge"
NOM_DE_SOUS_COMMANDE = r"[A-Za-z0-9][A-Za-z0-9_-]*"

DEFAUTS: dict[str, Any] = {
    "flux": True,
    "delai_s": 5,
    "general": "forge",
    "profils": None,
    "outils": ["write_file", "patch"],
    "exceptions": ["kanban/workspaces", "kanban/boards/*/workspaces"],
    "sous_commandes": [
        "config",
        "profile",
        "gateway",
        "cron",
        "skills",
        "plugins",
        "update",
        "setup",
    ],
    # Arbitrage 6 de l'intégration de la vague 2 : les commandes catastrophiques refusées à
    # l'orchestratrice, en motifs `approvals.deny` (fnmatch, sans casse, sur la commande entière
    # et sur chaque commande qu'elle porte, tools/approval_floors.py:23-43). Hermes bloque déjà
    # rm -rf de / et de ~, mkfs, dd vers un disque, l'arrêt de la machine
    # (tools/approval_detection.py:108-140) ; ces motifs ajoutent ce qui manque sur un Mac.
    # Une étoile entre crochets est littérale : `/users/[*]` ne vise que le glob du shell.
    "catastrophiques": [
        "diskutil erase*",
        "diskutil secureerase*",
        "diskutil zerodisk*",
        "diskutil randomdisk*",
        "diskutil partitiondisk*",
        "diskutil apfs delete*",
        "diskutil apfs erase*",
        "csrutil disable*",
        "csrutil authenticated-root disable*",
        "spctl --master-disable*",
        "spctl --global-disable*",
        "fdesetup disable*",
        "nvram -c*",
        "tmutil delete *",
        "tmutil deletelocalsnapshots *",
        "tmutil disable*",
        "rm * /users",
        "rm * /users/",
        "rm * /users/[*]",
        "rm * /system",
        "rm * /system/",
        "rm * /system/[*]",
        "rm * /applications",
        "rm * /applications/",
        "rm * /applications/[*]",
        "rm * /library",
        "rm * /library/",
        "rm * /library/[*]",
        "rm * /private",
        "rm * /private/",
        "rm * /private/[*]",
    ],
}

_TEXTES_PLEINS = {"type": "array", "items": {"type": "string", "pattern": ".+"}}

FRAGMENT: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "description": "La garde de la Forge : jamais d'écriture dans la config de Hermes (V2-10).",
    "properties": {
        "flux": {"type": "boolean"},
        # Le validateur partagé n'a pas de minimum exclusif : 0.001 borne par le bas ce que
        # `lire` refuse à zéro.
        "delai_s": {"type": "number", "minimum": 0.001, "maximum": 25},
        "general": {"type": "string", "pattern": r".*\S.*"},
        "profils": {
            "type": ["array", "null"],
            "items": {"type": "string", "pattern": r".*\S.*"},
        },
        "outils": {"type": "array", "items": {"type": "string", "pattern": r".*\S.*"}},
        "exceptions": _TEXTES_PLEINS,
        "sous_commandes": {
            "type": "array",
            "minItems": 1,
            "items": {"type": "string", "pattern": NOM_DE_SOUS_COMMANDE},
        },
        "catastrophiques": {
            "type": "array",
            "items": {"type": "string", "pattern": r".*\S.*"},
        },
    },
}


class ReglageRefuse(ValueError):
    """Un réglage `gardes_forge.*` refusé ; le texte nomme la clé pointée."""


def _refuser(cle: str, attendu: str, trouve: Any) -> None:
    raise ReglageRefuse(f"{cle} : {attendu} attendu, reçu {trouve!r}")


def _texte_plein(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _liste_de_textes(v: Any, cle: str) -> None:
    if not isinstance(v, list) or any(not _texte_plein(x) for x in v):
        _refuser(f"{CLE}.{cle}", "une liste de textes non vides", v)


def _motif_d_exception(x: Any) -> bool:
    if not _texte_plein(x):
        return False
    return not (x.startswith(("/", "~")) or ".." in x.split("/"))


def _valider(g: dict[str, Any]) -> None:
    for nom in g:
        if nom not in DEFAUTS:
            raise ReglageRefuse(f"{CLE}.{nom} : clé inconnue")
    if not isinstance(g["flux"], bool):
        _refuser(f"{CLE}.flux", "un booléen", g["flux"])
    d = g["delai_s"]
    if isinstance(d, bool) or not isinstance(d, (int, float)) or not 0 < d <= 25:
        _refuser(f"{CLE}.delai_s", "un nombre de 0 (exclu) à 25", d)
    if not _texte_plein(g["general"]):
        _refuser(f"{CLE}.general", "un texte non vide", g["general"])
    if g["profils"] is not None:
        _liste_de_textes(g["profils"], "profils")
    _liste_de_textes(g["outils"], "outils")
    ex = g["exceptions"]
    if not isinstance(ex, list) or not all(_motif_d_exception(x) for x in ex):
        _refuser(
            f"{CLE}.exceptions",
            "une liste de chemins relatifs, sans `..` ni `~`",
            ex,
        )
    sc = g["sous_commandes"]
    if (
        not isinstance(sc, list)
        or not sc
        or not all(
            isinstance(x, str) and re.fullmatch(NOM_DE_SOUS_COMMANDE, x) for x in sc
        )
    ):
        _refuser(f"{CLE}.sous_commandes", "une liste non vide de noms simples", sc)
    _liste_de_textes(g["catastrophiques"], "catastrophiques")


def lire(reglages: Any) -> dict[str, Any]:
    """La table `gardes_forge` des réglages, fusionnée sur `DEFAUTS` et validée.

    Lève `ReglageRefuse`, qui nomme la clé pointée.
    """
    if not isinstance(reglages, Mapping):
        _refuser("reglages", "une table", reglages)
    brut = reglages.get(CLE)
    if brut is None:
        brut = {}
    if not isinstance(brut, Mapping):
        _refuser(CLE, "une table", brut)
    fusionne = {**copy.deepcopy(DEFAUTS), **copy.deepcopy(dict(brut))}
    _valider(fusionne)
    return fusionne


def profils_de(reglages: Mapping[str, Any], cfg: Mapping[str, Any]) -> list[str]:
    """Les profils gardés d'après une table déjà lue (voir `profils_gardes`)."""
    if isinstance(cfg["profils"], list):
        return list(cfg["profils"])
    general = cfg["general"]
    generaux = reglages.get("generaux")
    if not isinstance(generaux, Mapping) or general not in generaux:
        raise ReglageRefuse(
            f"{CLE}.general : {general!r} n'est pas une clé de generaux"
        )
    profils = reglages.get("profils")
    suffixe = profils.get("suffixe_essai") if isinstance(profils, Mapping) else None
    if _texte_plein(suffixe):
        return [general, general + suffixe]
    return [general]


def profils_gardes(reglages: Any) -> list[str]:
    """`gardes_forge.profils` s'il est une liste ; sinon le général et son clone d'essai.

    Lève `ReglageRefuse` : réglages refusés, ou général absent des clés de `generaux`.
    """
    return profils_de(reglages, lire(reglages))
