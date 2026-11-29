"""A3-3 · Le tirage de l'échantillon, par script, parmi les cartes finies d'un passage.

Hermes n'a pas d'échantillonnage de revue ([source privée]) : ce tirage le tient.

- intensité 0 hors zone dangereuse : jamais tirée ;
- intensité 1 hors zone : `controle.echantillon` cartes par général (son `assignee`), ou toutes
  s'il y en a moins ; nul, toutes, et la sortie le dit (le doute contrôle) ;
- zone dangereuse, intensité 0 ou 1 : `ceil(controle.zone_dangereuse × n)` parmi les n ;
- intensité 2 ou 3 : non tirée, comptée à part, sa revue passe par la porte P7 (A6) ;
- fiche illisible, absente ou « intensité non justifiée » : tirée, et nommée.

C10-4 (R68) : `etats` donne l'intensité de chaque général (son `assignee`), rejouée de
l'historique. `normal` et `reduit` : la règle ci-dessus. `renforce` : toute carte d'intensité 1
et toute carte de zone dangereuse du général est tirée. `arret` : toute carte d'intensité 0 ou 1
du général est tirée. Sans `etats`, pour un général absent ou une carte sans assigné : la règle
ci-dessus, inchangée. Quel que soit l'état, la porte P7 et les fiches nommées ne changent pas.

C10-5 : la sortie porte `raisons`, chaque carte lue vers la règle qui a décidé de son sort.

Le hasard vient d'une graine : la même graine rend le même tirage ; sans graine, elle vient du
système, et la sortie la porte.
"""

from __future__ import annotations

import math
import random
import secrets
from collections import defaultdict
from typing import Any

from ._commun import RefusControle, reglage
from .intensite import intensite, lire_fiche
from .passage import ARRET, ETATS, RENFORCE

NON_CHIFFRE = "controle.echantillon non chiffré : toute carte d'intensité 1 est tirée"
PORTE_P7 = "P7 : intensité {niveau}, jamais tirée ; sa revue passe par la porte P7 (A6)"
NOMMEE = "fiche nommée, tirée : {refus}"
ZERO = "intensité 0 hors zone dangereuse : jamais tirée"
ARRETE = (
    "controle.passage.arret : général à l'arrêt, toute carte d'intensité 0 ou 1 est "
    "tirée (intensité {niveau}{zone})"
)
ZONE_RENFORCE = (
    "controle.zone_dangereuse, renforce : toute carte de zone dangereuse du général est "
    "tirée (intensité {niveau})"
)
UN_RENFORCE = (
    "controle.echantillon, renforce : toute carte d'intensité 1 du général est tirée"
)


def tirer(
    cartes: list[dict[str, Any]],
    reglages: dict[str, Any],
    *,
    graine: int | None = None,
    etats: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Les cartes tirées pour la revue, celles de la porte P7, celles nommées, et la raison
    de chaque sort."""
    if graine is None:
        graine = secrets.randbelow(2**32)
    if isinstance(graine, bool) or not isinstance(graine, int):
        raise RefusControle("graine : un entier attendu")
    taille = _echantillon(reglages)
    part = _part(reglages)
    etats = _etats(etats)
    tirees: set[str] = set()
    intensites: dict[str, int | None] = {}
    porte_p7: list[str] = []
    nommees: dict[str, str] = {}
    raisons: dict[str, str] = {}
    zone: list[str] = []
    par_general: dict[str, list[str]] = defaultdict(list)
    etat_de: dict[str, str | None] = {}
    for carte in cartes:
        ident = _identifiant(carte)
        try:
            fiche = lire_fiche(carte.get("body"))
            niveau = intensite(fiche, reglages)
        except ValueError as refus:
            intensites[ident] = None
            nommees[ident] = str(refus)
            raisons[ident] = NOMMEE.format(refus=refus)
            tirees.add(ident)
            continue
        intensites[ident] = niveau
        general = assigne(carte)
        etat = etats.get(general) if general is not None else None
        etat_de[ident] = etat
        en_zone = bool(fiche.get("zone_dangereuse"))
        if niveau >= 2:
            porte_p7.append(ident)
            raisons[ident] = PORTE_P7.format(niveau=niveau)
        elif etat == ARRET:
            tirees.add(ident)
            raisons[ident] = ARRETE.format(
                niveau=niveau, zone=", zone dangereuse" if en_zone else ""
            )
        elif en_zone and etat == RENFORCE:
            tirees.add(ident)
            raisons[ident] = ZONE_RENFORCE.format(niveau=niveau)
        elif en_zone:
            zone.append(ident)
        elif niveau == 1 and etat == RENFORCE:
            tirees.add(ident)
            raisons[ident] = UN_RENFORCE
        elif niveau == 1:
            par_general[str(carte.get("assignee") or "")].append(ident)
        else:
            raisons[ident] = ZERO + _en(etat)
    hasard = random.Random(graine)
    if zone:
        nombre = math.ceil(round(part * len(zone), 9))
        choisies = set(hasard.sample(sorted(zone), nombre))
        tirees |= choisies
        for ident in zone:
            raisons[ident] = (
                f"controle.zone_dangereuse ({part:g}) : "
                f"{_sort(ident in choisies)}, {nombre} sur {len(zone)} en zone "
                f"dangereuse{_en(etat_de[ident])}"
            )
    for general in sorted(par_general):
        candidates = sorted(par_general[general])
        nombre = len(candidates) if taille is None else min(taille, len(candidates))
        choisies = set(hasard.sample(candidates, nombre))
        tirees |= choisies
        for ident in candidates:
            raisons[ident] = _raison_echantillon(
                taille, ident in choisies, nombre, len(candidates), etat_de[ident]
            )
    sortie: dict[str, Any] = {
        "graine": graine,
        "tirees": [_identifiant(c) for c in cartes if _identifiant(c) in tirees],
        "porte_p7": porte_p7,
        "nommees": nommees,
        "intensites": intensites,
        "raisons": {_identifiant(c): raisons[_identifiant(c)] for c in cartes},
    }
    if taille is None:
        sortie["notes"] = [NON_CHIFFRE]
    return sortie


def _raison_echantillon(
    taille: int | None, tiree: bool, nombre: int, sur: int, etat: str | None
) -> str:
    if taille is None:
        return NON_CHIFFRE + _en(etat)
    return (
        f"controle.echantillon ({taille}) : {_sort(tiree)}, {nombre} sur {sur} "
        f"d'intensité 1 du général{_en(etat)}"
    )


def _sort(tiree: bool) -> str:
    return "tirée" if tiree else "non tirée"


def _en(etat: str | None) -> str:
    return f" ; général en {etat}" if etat else ""


def assigne(carte: dict[str, Any]) -> str | None:
    """Le général d'une carte, son `assignee` ; None sans assigné."""
    assignee = carte.get("assignee")
    return assignee if isinstance(assignee, str) and assignee else None


def _etats(etats: Any) -> dict[str, str]:
    if etats is None:
        return {}
    if not isinstance(etats, dict):
        raise RefusControle("etats : une table général vers intensité attendue")
    for general, etat in etats.items():
        if not isinstance(general, str) or etat not in ETATS:
            raise RefusControle(
                f"etats : l'intensité d'un général, une de {', '.join(ETATS)}, attendue"
            )
    return etats


def _identifiant(carte: dict[str, Any]) -> str:
    ident = carte.get("id") if isinstance(carte, dict) else None
    if not isinstance(ident, str) or not ident:
        raise RefusControle("carte sans id")
    return ident


def _echantillon(reglages: dict[str, Any]) -> int | None:
    taille = reglage(reglages, "controle.echantillon")
    if taille is not None and (
        isinstance(taille, bool) or not isinstance(taille, int) or taille < 0
    ):
        raise RefusControle(
            "controle.echantillon : un entier positif ou nul, ou null, attendu"
        )
    return taille


def _part(reglages: dict[str, Any]) -> float:
    part = reglage(reglages, "controle.zone_dangereuse")
    if (
        isinstance(part, bool)
        or not isinstance(part, (int, float))
        or not 0 <= part <= 1
    ):
        raise RefusControle("controle.zone_dangereuse : une part de 0 à 1 attendue")
    return float(part)
