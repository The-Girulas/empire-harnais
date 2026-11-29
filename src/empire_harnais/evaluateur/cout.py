"""Le coût d'un appel de modèle : la formule de Hermes et une table de prix (J2, A4-8).

La formule est celle de Hermes v0.22.5 (agent/usage_pricing.py:716-734 du Hermes installé) :
pour chaque catégorie de jetons, jetons × prix par million / 1 000 000, en décimal, sur
l'entrée, la sortie, le cache lu et le cache écrit. Une catégorie non nulle sans prix rend un
coût inconnu (:728-731), jamais zéro ; une catégorie nulle n'a pas besoin de prix (:731).
`reasoning_tokens` ne compte pas à part : il n'est pas dans la boucle de Hermes. Le coût est
rendu à 8 décimales.

Pourquoi une table : Hermes ne donne pas le coût au crochet `post_api_request`. Le crochet ne
reçoit que les catégories de jetons, `asdict(CanonicalUsage)` sans `raw_usage`
(agent/api_request_hooks.py:35-49 ; agent/turn_response_intake.py:92) ; Hermes n'écrit son
estimation que dans la `state.db`, par session.

La table : un YAML. Sous `prix`, chaque modèle, écrit comme le champ `modele` du flux, a ses
prix en dollars par million de jetons : `entree`, `sortie`, `cache_lu`, `cache_ecrit`. Les
autres clés du fichier sont ignorées. Sans chemin, la table du module (`prix.yaml`, à côté de
ce fichier). Elle ne passe par aucune clé d'empire.yaml : `modeles.selection` est reportée
(arbitrage A4 du pilote) ; `empire flux couts-cron --prix <fichier>` la remplace.
"""

from __future__ import annotations

import math
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import ROUND_HALF_EVEN, Decimal
from pathlib import Path
from types import MappingProxyType
from typing import Any

import yaml

TABLE_DU_MODULE = Path(__file__).resolve().parent / "prix.yaml"

# La catégorie de la table, puis la clé de `usage` qui porte ses jetons (CanonicalUsage,
# agent/usage_pricing.py:66-81 ; les mêmes noms que les colonnes de `sessions` de la state.db).
CATEGORIES: tuple[tuple[str, str], ...] = (
    ("entree", "input_tokens"),
    ("sortie", "output_tokens"),
    ("cache_lu", "cache_read_tokens"),
    ("cache_ecrit", "cache_write_tokens"),
)
UN_MILLION = Decimal(1_000_000)
HUIT_DECIMALES = Decimal("0.00000001")


class TableIllisible(ValueError):
    """La table des prix ne se lit pas : aucun coût n'en sort."""


@dataclass(frozen=True)
class Table:
    """La table des prix chargée. Opaque : elle se passe telle quelle à `cout_appel`."""

    source: str
    prix: Mapping[str, Mapping[str, Decimal]] = field(repr=False)


def _prix(valeur: Any, ou: str) -> Decimal:
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        raise TableIllisible(f"{ou} : un nombre est attendu")
    if not math.isfinite(valeur) or valeur < 0:
        raise TableIllisible(f"{ou} : un nombre positif ou nul est attendu")
    return Decimal(str(valeur))


def _prix_du_modele(modele: Any, entree: Any, fichier: Path) -> Mapping[str, Decimal]:
    if not isinstance(modele, str) or not isinstance(entree, dict):
        raise TableIllisible(
            f"{fichier} : prix.{modele} : une table de prix est attendue"
        )
    return MappingProxyType(
        {
            categorie: _prix(
                entree[categorie], f"{fichier} : prix.{modele}.{categorie}"
            )
            for categorie, _ in CATEGORIES
            if entree.get(categorie) is not None
        }
    )


def charger_table(chemin: str | os.PathLike | None = None) -> Table:
    """Lit une table des prix ; `None` : la table du module. Lève TableIllisible."""
    fichier = Path(chemin).expanduser() if chemin is not None else TABLE_DU_MODULE
    try:
        donnees = yaml.safe_load(fichier.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise TableIllisible(f"{fichier} : table des prix illisible ({exc})") from exc
    if not isinstance(donnees, dict) or not isinstance(donnees.get("prix"), dict):
        raise TableIllisible(f"{fichier} : la clé `prix`, une table de modèles, manque")
    prix = {
        modele: _prix_du_modele(modele, entree, fichier)
        for modele, entree in donnees["prix"].items()
    }
    return Table(str(fichier), MappingProxyType(prix))


def cout_appel(*, usage: Any, modele: Any, table: Table | None = None) -> float | None:
    """Le coût d'un appel en dollars, à 8 décimales ; None s'il est inconnu, jamais zéro à la
    place. Inconnu : pas d'usage, modèle absent de la table, catégorie non nulle sans prix, ou
    compte de jetons qui n'est pas un entier positif ou nul. `table=None` : celle du module."""
    if not isinstance(usage, Mapping) or not isinstance(modele, str):
        return None
    prix = (table if table is not None else charger_table()).prix.get(modele)
    if prix is None:
        return None
    montant = Decimal(0)
    for categorie, cle in CATEGORIES:
        jetons = usage.get(cle, 0)
        if isinstance(jetons, bool) or not isinstance(jetons, int) or jetons < 0:
            return None
        if categorie not in prix:
            if jetons:
                return None
            continue
        montant += Decimal(jetons) * prix[categorie] / UN_MILLION
    return float(montant.quantize(HUIT_DECIMALES, rounding=ROUND_HALF_EVEN))
