"""`empire citations verifier <registre>` (J3, C5 ; R48 ; docs/citations.md).

Codes (docs/INTERFACES.md, § 3) : 0 si le registre porte au moins un fait et que chacun est
vérifié ; 1 si un fait est refusé ou si le registre n'en porte aucun ; 2 pour une erreur
d'usage, nommée sur la sortie d'erreur. Avec `--json`, la sortie standard porte le rapport seul.
Sans `--json` : une ligne par fait refusé, puis une ligne de bilan. Aucune sortie ne porte le
texte d'une source, d'un fait ou d'une citation (C5-8).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from empire_harnais import config

from .sources import zones_interdites
from .verification import verifier

AIDE_CONFIG = (
    "empire.yaml, d'où viennent les zones interdites ; sans lui, l'ordre de "
    "config.charger ($EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml)"
)


def _montrer(valeur: Any) -> str:
    """Une valeur sur une seule ligne, entre guillemets, signes de contrôle échappés."""
    return json.dumps(valeur, ensure_ascii=False)


def _lignes(rapport: dict[str, Any]) -> list[str]:
    lignes = []
    for refus in rapport["refuses"]:
        ligne = f"refusé {_montrer(refus['fait'])} : {', '.join(refus['raisons'])}"
        if refus["source"] is not None:
            ligne += f" ; source {_montrer(refus['source'])}"
        lignes.append(ligne)
    faits, refuses = rapport["faits"], len(rapport["refuses"])
    if faits == 0:
        verdict = "aucun fait, un registre vide ne prouve rien"
    elif refuses:
        verdict = "refusé"
    else:
        verdict = "chaque citation est dans sa source"
    lignes.append(
        f"{faits} faits, {len(rapport['verifies'])} vérifiés, {refuses} refusés : {verdict}"
    )
    return lignes


def _verifier(args: argparse.Namespace) -> int:
    try:
        reglages = config.charger(args.config)
        rapport = verifier(
            args.registre, racine=args.racine, interdits=zones_interdites(reglages)
        )
    except (OSError, ValueError) as e:
        print(f"citations : {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rapport, ensure_ascii=False, indent=2))
    else:
        print("\n".join(_lignes(rapport)))
    return 0 if rapport["faits"] and not rapport["refuses"] else 1


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "citations",
        help="la voie légère des faits sourcés : verifier (docs/citations.md)",
        description="La voie légère des citations (R48) : verifier un registre de faits.",
    )
    actions = p.add_subparsers(dest="action", required=True)
    aide = (
        "relit chaque citation mot pour mot dans sa source ; refuse un fait sans source"
    )
    v = actions.add_parser("verifier", help=aide, description=aide)
    v.add_argument("registre", help="le registre Markdown des faits")
    v.add_argument(
        "--racine",
        help=(
            "le dossier sous lequel toute source doit être ; relatif, il part du dossier "
            "du registre, comme une source ; défaut : le dossier du registre"
        ),
    )
    v.add_argument("--config", help=AIDE_CONFIG)
    v.add_argument(
        "--json", action="store_true", help="le rapport, seul document de la sortie"
    )
    v.set_defaults(func=_verifier)
