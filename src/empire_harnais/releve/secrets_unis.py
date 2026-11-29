"""La forme d'une clé à forme de secret, à la relève : deux règles unies (A7-7 (b), J2).

- La règle de Hermes, portée telle quelle (`secrets_reglages.cle_secrete`,
  hermes_cli/config.py:2952-2971), jugée sur le chemin pointé et sur le nom nu.
- Le relevé des secrets du dépôt (`depot.releve.cles` et `depot.releve.suffixes`,
  `depot/defauts.yaml:37-58`), jugé sur le nom nu. Il ajoute `password_hash` (le hash scrypt du
  tableau de bord), que Hermes ne masque pas.

Les noms et suffixes du dépôt sont ceux du module, plus ceux des réglages : un réglage peut en
ajouter, jamais en retirer. Les exceptions du dépôt (`voice.record_key`) ne s'appliquent pas ici :
la règle de Hermes la juge secrète, et l'union ne fait que refuser davantage.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.releve import secrets_reglages

DEPOT_DEFAUTS = Path(__file__).resolve().parents[1] / "depot" / "defauts.yaml"
Regles = tuple[frozenset, tuple]

MOTIF_DEPOT = (
    "valeur en clair d'une clé que le relevé des secrets du dépôt nomme (depot.releve.cles et "
    "depot.releve.suffixes, depot/defauts.yaml:37-58) ; seule une référence ${VAR} est admise, "
    "la valeur va au .env du profil, geste du pilote"
)


def regles_depot(reglages: dict[str, Any] | None = None) -> Regles:
    """(noms, suffixes) du relevé des secrets du dépôt, en minuscules."""
    brut = yaml.safe_load(DEPOT_DEFAUTS.read_text(encoding="utf-8"))["depot"]["releve"]
    noms, suffixes = set(brut["cles"]), set(brut["suffixes"])
    if reglages:
        noms |= set(config.valeur(reglages, "depot.releve.cles", []) or [])
        suffixes |= set(config.valeur(reglages, "depot.releve.suffixes", []) or [])
    return (
        frozenset(str(n).lower() for n in noms),
        tuple(sorted(str(s).lower() for s in suffixes)),
    )


def du_depot(nom: str, regles: Regles) -> bool:
    feuille = str(nom).lower().replace("-", "_")
    noms, suffixes = regles
    return feuille in noms or feuille.endswith(suffixes)


def cle_secrete(chemin: str, nom: str, regles: Regles) -> bool:
    """Hermes, sur le chemin et sur le nom nu ; le dépôt, sur le nom nu."""
    return (
        secrets_reglages.cle_secrete(chemin)
        or secrets_reglages.cle_secrete(nom)
        or du_depot(nom, regles)
    )


def noeuds(chemin: str, nom: str, valeur: Any) -> Iterator[tuple[str, str, Any]]:
    """(chemin pointé, nom nu, valeur) de la clé, puis de chaque clé d'une table ou d'une liste
    qu'elle porte ; un élément de liste se nomme par son indice (`custom_providers.0.api_key`)."""
    yield chemin, nom, valeur
    if isinstance(valeur, dict):
        for k, v in valeur.items():
            yield from noeuds(f"{chemin}.{k}", str(k), v)
    elif isinstance(valeur, list):
        for i, v in enumerate(valeur):
            yield from noeuds(f"{chemin}.{i}", str(i), v)


def _nom(chemin: str) -> str:
    return chemin.rsplit(".", 1)[-1]


def porte_un_secret(chemin: str, valeur: Any, regles: Regles) -> bool:
    """Vrai si la clé, ou une clé de la table ou de la liste qu'elle porte, a la forme d'un secret."""
    return any(
        cle_secrete(c, n, regles) for c, n, _ in noeuds(chemin, _nom(chemin), valeur)
    )


def feuilles_en_clair(chemin: str, valeur: Any, regles: Regles) -> list[str]:
    """Les feuilles à forme de secret dont la valeur est une chaîne non vide qui n'est pas une
    référence ${VAR} (le relevé, A7-1)."""
    return [
        c
        for c, n, v in noeuds(chemin, _nom(chemin), valeur)
        if isinstance(v, str)
        and v.strip()
        and not secrets_reglages.est_reference(v)
        and cle_secrete(c, n, regles)
    ]


def refus_du_depot(cle: str, valeur: Any, regles: Regles) -> list[str]:
    """Les chemins qu'un réglage du manifeste porterait en clair sous un nom du dépôt : la valeur
    jugée ouverte, comme Hermes l'écrirait (`secrets_reglages.ouvrir`)."""
    ouverte = secrets_reglages.ouvrir(valeur)
    return [
        c
        for c, n, v in noeuds(str(cle), _nom(str(cle)), ouverte)
        if du_depot(n, regles) and not secrets_reglages.est_reference(v)
    ]
