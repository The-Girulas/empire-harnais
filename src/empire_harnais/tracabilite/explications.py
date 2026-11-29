"""Les explications d'écart : un fichier YAML aux tables facultatives cartes, exigences, rejeu."""

from __future__ import annotations

from typing import Any

import yaml

from . import reglages as rt

SORTES = ("cartes", "exigences", "rejeu")


def charger(reglages: dict[str, Any]) -> dict[str, dict[str, str]]:
    """Les trois tables (vides sans fichier). Une raison vide ou non textuelle lève."""
    tables: dict[str, dict[str, str]] = {sorte: {} for sorte in SORTES}
    brut = rt.chemin_ou_nul(reglages, rt.CLE_EXPLICATIONS)
    if brut is None:
        return tables
    chemin = rt.resoudre(reglages, brut)
    try:
        donnees = yaml.safe_load(chemin.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as erreur:
        raise ValueError(
            f"{rt.CLE_EXPLICATIONS} : fichier illisible ({type(erreur).__name__})"
        ) from erreur
    if donnees is None:
        return tables
    if not isinstance(donnees, dict):
        raise ValueError(f"{rt.CLE_EXPLICATIONS} : une table de tables est attendue")
    for sorte in SORTES:
        table = donnees.get(sorte)
        if table is None:
            continue
        if not isinstance(table, dict):
            raise ValueError(f"{rt.CLE_EXPLICATIONS} : la table {sorte} est attendue")
        for cle, raison in table.items():
            if not isinstance(raison, str) or not raison.strip():
                raise ValueError(
                    f"{rt.CLE_EXPLICATIONS} : raison vide ou non textuelle pour "
                    f"{sorte} {cle}"
                )
            tables[sorte][str(cle)] = raison
    return tables


def appliquer(
    sorte: str, cles: list[str], table: dict[str, str]
) -> tuple[list[str], list[dict[str, str]], list[dict[str, str]]]:
    """(écarts restants, expliqués, explications sans objet) pour les écarts `cles`."""
    presentes = set(cles)
    restants = [c for c in cles if c not in table]
    expliques = [
        {"sorte": sorte, "cle": c, "raison": table[c]} for c in cles if c in table
    ]
    sans_objet = [
        {"sorte": sorte, "cle": c} for c in sorted(table) if c not in presentes
    ]
    return restants, expliques, sans_objet
