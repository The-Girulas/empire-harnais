"""`empire config` : vérifier un fichier de réglages, montrer une clé et son origine.

Codes de sortie : 0 accepté, 1 refusé, 2 erreur d'usage (fichier nommé introuvable).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import yaml

from empire_harnais import config

_RECHERCHE = "par défaut : $EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml"


def register(sub: argparse._SubParsersAction) -> None:
    """Pose `empire config verifier [fichier]` et `empire config montrer [cle]`."""
    parser = sub.add_parser("config", help="réglages : vérifier et montrer empire.yaml")
    actions = parser.add_subparsers(dest="action", required=True)

    v = actions.add_parser(
        "verifier", help="valide un fichier, défauts des modules compris"
    )
    v.add_argument("fichier", nargs="?", help=_RECHERCHE)
    v.add_argument("--json", action="store_true", help="rapport en JSON")
    v.set_defaults(func=verifier)

    m = actions.add_parser(
        "montrer", help="montre les réglages fusionnés, ou une seule clé"
    )
    m.add_argument("cle", nargs="?", help="clé pointée, par exemple patron.boucle_max")
    m.add_argument("--fichier", help=f"fichier de réglages ; {_RECHERCHE}")
    m.add_argument(
        "--origine", action="store_true", help="une ligne par valeur, avec sa source"
    )
    m.add_argument("--json", action="store_true", help="valeur en JSON")
    m.set_defaults(func=montrer)


def _charger(fichier: str | None) -> config.Resultat | None:
    try:
        return config.charger_detail(fichier)
    except FileNotFoundError as e:
        print(f"erreur : {e}", file=sys.stderr)
        return None


def _imprimer_refus(resultat: config.Resultat) -> None:
    for erreur in resultat.erreurs:
        print(erreur.ligne())


def verifier(args: argparse.Namespace) -> int:
    """Une ligne « accepté », ou une ligne par refus nommé."""
    resultat = _charger(args.fichier)
    if resultat is None:
        return 2
    if args.json:
        rapport = {
            "accepte": not resultat.erreurs,
            "fichier": str(resultat.fichier) if resultat.fichier else None,
            "erreurs": [e.en_dict() for e in resultat.erreurs],
        }
        print(json.dumps(rapport, ensure_ascii=False, indent=2))
    elif resultat.erreurs:
        _imprimer_refus(resultat)
    else:
        print(f"accepté : {resultat.fichier or 'défauts seuls, aucun fichier'}")
    return 1 if resultat.erreurs else 0


def _feuilles(v: Any, prefixe: str):
    if isinstance(v, dict) and v:
        for cle, x in v.items():
            yield from _feuilles(x, f"{prefixe}.{cle}" if prefixe else str(cle))
    else:
        yield prefixe, v


def _texte(v: Any) -> str:
    if isinstance(v, (dict, list)):
        return yaml.safe_dump(v, allow_unicode=True, sort_keys=False).rstrip()
    if v is None or isinstance(v, bool):
        return json.dumps(v)
    return str(v)


def montrer(args: argparse.Namespace) -> int:
    """La valeur fusionnée d'une clé (ou de tout), en YAML, en JSON, ou ligne à ligne avec sa source."""
    resultat = _charger(args.fichier)
    if resultat is None:
        return 2
    if resultat.erreurs:
        _imprimer_refus(resultat)
        return 1
    try:
        v = (
            config.valeur(resultat.reglages, args.cle)
            if args.cle
            else resultat.reglages
        )
    except KeyError:
        print(f"{args.cle} : (absente) ; attendu : une clé des réglages fusionnés")
        return 1
    if args.json:
        print(json.dumps(v, ensure_ascii=False, indent=2, default=str))
    elif args.origine:
        for cle, x in _feuilles(v, args.cle or ""):
            texte = json.dumps(x, ensure_ascii=False, default=str)
            print(f"{cle} = {texte}  ({resultat.origine(cle)})")
    else:
        print(_texte(v))
    return 0
