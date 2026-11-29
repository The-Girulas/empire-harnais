"""Les modes de crise, ce qu'ils allument et les déclencheurs fixés d'avance (K-1, K-2)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from empire_harnais import config
from empire_harnais.crise import _temps


class ActeRefuse(ValueError):
    """Un acte refusé : toutes ses raisons, et rien d'écrit."""

    def __init__(self, raisons: list[str]):
        self.raisons = list(raisons)
        super().__init__("acte refusé : " + " ; ".join(self.raisons))


MODES_PAR_DEFAUT: tuple[str, ...] = (
    "veille",
    "vigilance",
    "alerte",
    "crise",
    "crise_majeure",
)

DECLENCHEURS_PAR_DEFAUT: dict[str, list[str]] = {
    "vigilance": ["signal_faible", "un_seul_domaine", "reversible"],
    "alerte": [
        "deuxieme_domaine",
        "visible_exterieur",
        "analyse_sans_resolution",
        "horloge_legale",
    ],
    "crise": ["enjeux_depassent", "irreversible_proche"],
    "crise_majeure": [
        "plusieurs_domaines",
        "autorites_exterieures",
        "enjeux_existentiels",
    ],
}

MODE2_ANALYSE_PAR_DEFAUT = "1h"


def _cle(reglages: dict[str, Any] | None, cle: str, defaut: Any) -> Any:
    valeur = config.valeur(reglages or {}, cle, None)
    return defaut if valeur is None else valeur


def modes(reglages: dict[str, Any] | None) -> list[str]:
    """`crise.modes`, sinon les cinq modes par défaut."""
    return [str(m) for m in _cle(reglages, "crise.modes", MODES_PAR_DEFAUT)]


def rang(mode: str, reglages: dict[str, Any] | None) -> int:
    """L'indice du mode ; un mode inconnu lève ActeRefuse."""
    liste = modes(reglages)
    if mode not in liste:
        raise ActeRefuse([f"mode inconnu : {mode!r} (modes : {', '.join(liste)})"])
    return liste.index(mode)


def allume(mode: str, reglages: dict[str, Any] | None) -> list[str]:
    """Ce qu'allument les modes de rang 1 jusqu'au mode, sans doublon, dans l'ordre."""
    liste = modes(reglages)
    table = _cle(reglages, "crise.allume", {})
    vu: list[str] = []
    for m in liste[1 : rang(mode, reglages) + 1]:
        for element in table.get(m) or []:
            if element not in vu:
                vu.append(element)
    return vu


def _scenario(reglages: dict[str, Any] | None, scenario: str) -> dict[str, Any]:
    table = _cle(reglages, "crise.scenarios", {})
    if scenario not in table:
        raise ActeRefuse([f"scénario inconnu : {scenario!r}"])
    return table[scenario] or {}


def declencheurs(
    mode: str, reglages: dict[str, Any] | None, scenario: str | None = None
) -> list[str]:
    """Les déclencheurs communs du mode, puis ceux du scénario, sans doublon."""
    rang(mode, reglages)
    communs = _cle(reglages, "crise.declencheurs", DECLENCHEURS_PAR_DEFAUT)
    rendu = list(communs.get(mode) or [])
    if scenario is not None:
        propres = (_scenario(reglages, scenario).get("declencheurs") or {}).get(mode)
        for d in propres or []:
            if d not in rendu:
                rendu.append(d)
    return rendu


def horloges_du_scenario(
    reglages: dict[str, Any] | None, scenario: str | None
) -> list[str]:
    """Les régimes d'horloge qu'un scénario lance."""
    if scenario is None:
        return []
    return list(_scenario(reglages, scenario).get("horloges") or [])


def mode_conseille(
    signaux: Any, reglages: dict[str, Any] | None, scenario: str | None = None
) -> str:
    """Le mode le plus haut dont un déclencheur est dans `signaux` ; sinon le rang 0."""
    liste = modes(reglages)
    signaux = set(signaux)
    conseille = liste[0]
    for m in liste[1:]:
        if signaux & set(declencheurs(m, reglages, scenario)):
            conseille = m
    return conseille


def signaux_du_temps(
    debut_analyse: datetime, maintenant: datetime, reglages: dict[str, Any] | None
) -> set[str]:
    """`analyse_sans_resolution` quand l'analyse dure depuis `crise.mode2_analyse`."""
    seuil = _temps.duree(
        _cle(reglages, "crise.mode2_analyse", MODE2_ANALYSE_PAR_DEFAUT)
    )
    if maintenant - debut_analyse >= seuil:
        return {"analyse_sans_resolution"}
    return set()
