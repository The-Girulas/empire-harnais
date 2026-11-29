"""C10 · La ligne de tirage de l'historique d'intensité (R68), commune à la routine et à la
simulation.

Chaque tirage ajoute une ligne JSON par général dont une carte est lue, rangées par général,
celle du général `null` (les cartes sans assigné) en dernier. Ses champs : `horodatage` (UTC,
suffixe `Z`), `type` (`tirage`), `general`, `intensite`, `raison`, `graine` et `cartes`. Chaque
carte, dans l'ordre de lecture, porte `carte`, `niveau` (0 à 3, ou null pour une fiche nommée),
`tiree` et `raison`. Jamais le corps d'une carte ; un texte à forme de secret
(`secrets.motifs`) y est masqué. Une ligne écrite n'est jamais récrite, et une carte déjà
écrite par un tirage ne l'est pas deux fois.

L'intensité d'un général est son état avant le tirage, rejoué de l'historique (A3-2) ; la
raison dit d'où il vient (C10-3) : général nouveau, la dernière transition, ou son départ.
Une ligne de tirage ne compte jamais comme un lot (`controle/passage.py`).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ._commun import masquer
from .echantillon import assigne
from .passage import NORMAL, TIRAGE, Rejeu, _ajouter, est_tirage, rejouer

GENERAL_NOUVEAU = "général nouveau"
SANS_ASSIGNE = (
    "aucun assigné : la règle d'A3-3 (controle.echantillon, controle.zone_dangereuse), "
    "sans intensité de général"
)


def generaux(cartes: list[dict[str, Any]]) -> list[str]:
    """Les généraux des cartes lues, leur `assignee`, sans les cartes sans assigné."""
    return sorted({g for g in (assigne(c) for c in cartes) if g is not None})


def intensites(
    lignes: list[dict[str, Any]], noms: list[str], reglages: dict[str, Any]
) -> dict[str, tuple[str, str]]:
    """L'intensité de chaque général avant le tirage, et sa raison (C10-3)."""
    rendu = {}
    for general in noms:
        rejeu = rejouer(lignes, general, reglages)
        rendu[general] = (rejeu.etat, _raison(rejeu))
    return rendu


def _raison(rejeu: Rejeu) -> str:
    if rejeu.lignes == 0:
        return f"{GENERAL_NOUVEAU} : controle.intensite_initiale_general ({rejeu.etat})"
    if rejeu.regle is not None:
        return (
            f"{rejeu.regle} : {rejeu.etat} depuis le lot de la carte {rejeu.carte}, "
            "la dernière transition"
        )
    return (
        f"sans transition depuis sa première ligne : son départ ({rejeu.etat}), posé par "
        "controle.intensite_initiale_general"
    )


def sorts(
    cartes: list[dict[str, Any]],
    tirage: dict[str, Any],
    ecartees: dict[str, str],
    refusees: dict[str, str],
) -> dict[str, tuple[bool, str]]:
    """Le sort de chaque carte lue et sa raison : celle du tirage, puis la routine (C10-5).
    Une carte écartée (`profils.controleur`) n'est pas tirée ; une carte dont le paquet est
    refusé reste tirée."""
    tirees = set(tirage["tirees"])
    rendu = {}
    for carte in cartes:
        ident = carte["id"]
        raison = tirage["raisons"][ident]
        if ident in ecartees:
            rendu[ident] = (False, f"{ecartees[ident]} ; au tirage, {raison}")
        elif ident in refusees:
            rendu[ident] = (True, f"{raison} ; paquet refusé, {refusees[ident]}")
        else:
            rendu[ident] = (ident in tirees, raison)
    return rendu


def lignes(
    cartes: list[dict[str, Any]],
    tirage: dict[str, Any],
    etats: dict[str, tuple[str, str]],
    sorts_: dict[str, tuple[bool, str]],
    horodatage: str,
    bases: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Une ligne de tirage par général des `cartes`, rangées par général, null en dernier.
    Avec `bases` (V2-4, l'état rejoué avant l'observation), la ligne d'un général porte aussi
    `intensite_base`."""
    par_general: dict[str | None, list[dict[str, Any]]] = {}
    for carte in cartes:
        ident = carte["id"]
        tiree, raison = sorts_[ident]
        par_general.setdefault(assigne(carte), []).append(
            {
                "carte": ident,
                "niveau": tirage["intensites"][ident],
                "tiree": tiree,
                "raison": raison,
            }
        )
    ordre: list[str | None] = sorted(g for g in par_general if g is not None)
    if None in par_general:
        ordre.append(None)
    rendu = []
    for general in ordre:
        intensite, raison = (
            (NORMAL, SANS_ASSIGNE) if general is None else etats[general]
        )
        ligne = {
            "horodatage": horodatage,
            "type": TIRAGE,
            "general": general,
            "intensite": intensite,
            "raison": raison,
            "graine": tirage["graine"],
            "cartes": par_general[general],
        }
        if bases is not None and general is not None:
            ligne = {**ligne, "intensite_base": bases[general]}
        rendu.append(ligne)
    return rendu


def cartes_ecrites(lignes_lues: list[dict[str, Any]]) -> set[str]:
    """Les cartes que porte déjà une ligne de tirage de l'historique."""
    return {
        entree.get("carte")
        for ligne in lignes_lues
        if est_tirage(ligne)
        for entree in (ligne.get("cartes") or [])
        if isinstance(entree, dict)
    }


def masquer_lignes(
    lignes_: list[dict[str, Any]], compiles: list[re.Pattern]
) -> list[dict[str, Any]]:
    """Une copie des lignes où chaque texte à forme de secret est masqué (C10-12)."""
    return [_masquer(ligne, compiles) for ligne in lignes_]


def _masquer(valeur: Any, compiles: list[re.Pattern]) -> Any:
    if isinstance(valeur, str):
        return masquer(valeur, compiles)
    if isinstance(valeur, dict):
        return {k: _masquer(v, compiles) for k, v in valeur.items()}
    if isinstance(valeur, list):
        return [_masquer(v, compiles) for v in valeur]
    return valeur


def ecrire(chemin: str | Path, lignes_: list[dict[str, Any]]) -> None:
    """Ajoute les lignes à l'historique ; les octets d'avant restent en tête."""
    if lignes_:
        _ajouter(
            Path(chemin),
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lignes_),
        )
