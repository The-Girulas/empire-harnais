"""`empire generaux` : les contrôles des généraux de J3 (paquet C7, R17, R19, R75, R76).

Quatre actions, chacune en lecture seule, sans sous-processus ni réseau :
- `soul` : la SOUL de chaque profil tient en une page, le reste est en skills (R17) ;
- `outils` : les outils permanents sous le plafond, le noyau visible, d'après le relevé de
  `hermes prompt-size` (R75) ;
- `echanges` : chaque `message_agent` du flux et sa trace au Tableau ou au registre (R76) ;
- `scripts` : la recherche des scripts et des skills qui écrivent directement à un bot (R19).

Codes : 0 si tout tient ; 1 sinon ; 2 pour une erreur d'usage, écrite sur l'erreur standard.
`--json` rend le rapport entier ; sans lui, une ligne par manque, puis une ligne de résumé.
Toute sortie passe par le masque de `secrets.motifs`. L'enregistrement de la branche dans
`empire_harnais/cli.py` se fait à l'intégration.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from typing import Any

from . import generaux_echanges, generaux_outils, generaux_scripts, generaux_soul
from .generaux_commun import (
    ErreurUsage,
    charger,
    compiler,
    dossier_hermes,
    masquer,
    motifs_secrets,
)

Resultat = tuple[dict[str, Any], list[str], int]


def _code(non_tenus: int) -> int:
    return 0 if non_tenus == 0 else 1


def _soul(args: argparse.Namespace, reglages: dict, secrets: list[str]) -> Resultat:
    rapport = generaux_soul.mesurer(reglages, dossier_hermes(reglages), args.profil)
    return rapport, generaux_soul.lignes(rapport), _code(rapport["non_tenus"])


def _outils(args: argparse.Namespace, reglages: dict, secrets: list[str]) -> Resultat:
    rapport = generaux_outils.juger(
        reglages, args.releve, args.correspondance, args.profil
    )
    return rapport, generaux_outils.lignes(rapport), _code(rapport["non_tenus"])


def _echanges(args: argparse.Namespace, reglages: dict, secrets: list[str]) -> Resultat:
    rapport = generaux_echanges.tracer(
        args.flux,
        args.kanban or [],
        args.registre or [],
        args.delai_s,
        dossier_hermes(reglages),
    )
    return rapport, generaux_echanges.lignes(rapport), _code(rapport["sans_trace"])


def _scripts(args: argparse.Namespace, reglages: dict, secrets: list[str]) -> Resultat:
    options = {
        "crontab": args.crontab,
        "racines": args.racine or [],
        "explications": args.explications,
    }
    rapport = generaux_scripts.chercher(dossier_hermes(reglages), options, secrets)
    resume = rapport["resume"]
    return (
        rapport,
        generaux_scripts.lignes(rapport),
        _code(resume["directs"] + resume["non_lus"]),
    )


ACTIONS: dict[str, Callable[[argparse.Namespace, dict, list[str]], Resultat]] = {
    "soul": _soul,
    "outils": _outils,
    "echanges": _echanges,
    "scripts": _scripts,
}


def executer(args: argparse.Namespace) -> int:
    """Lance l'action : 0, 1 ou 2. Rien n'est écrit hors de la sortie et de l'erreur."""
    compiles = compiler(motifs_secrets(None))
    try:
        reglages = charger(args.config)
        secrets = motifs_secrets(reglages)
        compiles = compiler(secrets)
        rapport, sortie, code = ACTIONS[args.action](args, reglages, secrets)
    except ErreurUsage as e:
        message = f"empire generaux {args.action} : {e}"
        print(masquer(message, compiles), file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(masquer(rapport, compiles), ensure_ascii=False, indent=2))
    else:
        for ligne in sortie:
            print(masquer(ligne, compiles))
    return code


# ---------------------------------------------------------------- la ligne de commande


def _communes(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        default=None,
        metavar="empire.yaml",
        help="le fichier de réglages (défaut : les lieux de config.charger)",
    )
    parser.add_argument(
        "--json", action="store_true", help="le rapport entier, en JSON"
    )
    parser.set_defaults(func=executer)


def _profils(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--profil",
        action="append",
        default=None,
        metavar="nom",
        help="restreint le rapport à ce profil (répétable)",
    )


def register(subparsers: Any) -> None:
    """Pose `generaux` et ses quatre actions : soul, outils, echanges, scripts."""
    p = subparsers.add_parser(
        "generaux",
        help="les contrôles des généraux : soul, outils, echanges, scripts (J3)",
        description=(
            "Les contrôles des généraux, en lecture seule : la SOUL en une page (R17), "
            "les outils sous le plafond (R75), la trace des échanges (R76), la recherche "
            "des écritures directes à un bot (R19). Codes : 0, 1, 2 (erreur d'usage)."
        ),
    )
    actions = p.add_subparsers(dest="action", required=True, metavar="action")

    soul = actions.add_parser("soul", help="la SOUL de chaque profil (R17)")
    _profils(soul)
    _communes(soul)

    outils = actions.add_parser("outils", help="les outils actifs par profil (R75)")
    outils.add_argument(
        "--releve",
        required=True,
        metavar="dossier",
        help="un sous-dossier par profil, un JSON de `hermes prompt-size` par plateforme",
    )
    outils.add_argument(
        "--correspondance",
        default=None,
        metavar="fichier",
        help="un YAML {élément du noyau: [ensemble, ...]} qui remplace celui du module",
    )
    _profils(outils)
    _communes(outils)

    echanges = actions.add_parser(
        "echanges", help="les échanges entre généraux et leurs traces (R76)"
    )
    echanges.add_argument(
        "--flux", action="append", required=True, metavar="fichier", help="répétable"
    )
    echanges.add_argument(
        "--kanban",
        action="append",
        default=None,
        metavar="kanban.db",
        help=(
            "une base du Tableau, lue sur une copie temporaire hors de chemins.hermes "
            "(répétable)"
        ),
    )
    echanges.add_argument(
        "--registre",
        action="append",
        default=None,
        metavar="fichier",
        help="un registre Markdown (répétable)",
    )
    echanges.add_argument(
        "--delai-s",
        dest="delai_s",
        type=int,
        default=None,
        metavar="n",
        help=f"l'écart permis entre l'échange et sa trace (défaut : {generaux_echanges.DELAI_S})",
    )
    _communes(echanges)

    scripts = actions.add_parser(
        "scripts", help="la recherche des écritures directes à un bot (R19)"
    )
    scripts.add_argument(
        "--crontab",
        default=None,
        metavar="fichier",
        help="le relevé de la crontab, noms seuls",
    )
    scripts.add_argument(
        "--racine",
        action="append",
        default=None,
        metavar="dossier",
        help="un dossier de plus à chercher (répétable)",
    )
    scripts.add_argument(
        "--explications",
        default=None,
        metavar="fichier",
        help="un YAML explications: [{chemin, voie, raison}]",
    )
    _communes(scripts)
