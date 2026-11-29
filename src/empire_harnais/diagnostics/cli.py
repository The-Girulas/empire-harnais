"""`empire diagnostics verifier <fichier> --domaine <domaine>` (J3, C6 ; R74 ; docs/diagnostics.md).

Codes (docs/INTERFACES.md, § 3) : 0 sans avis nouveau, fichier non concerné compris ; 1 au
moins un avis nouveau ; 2 une erreur d'usage, rendue par la fonction et nommée sur la sortie
d'erreur. Avec `--json`, la sortie standard porte un seul objet JSON. Aucune sortie ne porte
une chaîne qui répond à un motif de `secrets.motifs` (C6-12).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any

from empire_harnais import config

from . import (
    DOMAINES,
    CLE_MOTIFS,
    apres_ecriture,
    formater,
    sonde_http,
    zones_interdites,
)
from .commun import compiler_motifs, masquer

AIDE_CONFIG = (
    "empire.yaml, d'où viennent les motifs de secrets.motifs et les zones que le parcours "
    "des liens évite (chemins.personnel, chemins.banc_cache) ; sans lui, l'ordre de "
    "config.charger ($EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml)"
)


class ErreurUsage(Exception):
    """Une erreur d'usage : le code 2 et une ligne sur la sortie d'erreur."""


def _reglages(chemin: str | None) -> tuple[list[str], tuple[str, ...]]:
    """Les motifs de `secrets.motifs` et les zones interdites, lus dans les réglages."""
    try:
        reglages = config.charger(chemin)
    except (OSError, ValueError) as e:
        raise ErreurUsage(f"réglages illisibles : {e}") from None
    motifs = config.valeur(reglages, CLE_MOTIFS, config.du_socle(CLE_MOTIFS))
    if not isinstance(motifs, list):
        raise ErreurUsage(f"réglages illisibles : {CLE_MOTIFS} n'est pas une liste")
    return [str(m) for m in motifs], zones_interdites(reglages)


def _lire(chemin: str) -> str:
    with open(chemin, encoding="utf-8", errors="replace") as f:
        return f.read()


def _juger(
    args: argparse.Namespace, motifs: list[str], zones: tuple[str, ...]
) -> dict[str, Any]:
    if args.domaine not in DOMAINES:
        raise ErreurUsage(
            f"domaine inconnu : {args.domaine!r} ; attendu l'un de {', '.join(DOMAINES)}"
        )
    if not os.path.isfile(args.fichier):
        raise ErreurUsage(
            f"fichier absent ou qui n'est pas un fichier : {args.fichier}"
        )
    avant = None
    if args.avant is not None:
        if not os.path.isfile(args.avant):
            raise ErreurUsage(f"fichier --avant absent : {args.avant}")
        try:
            avant = _lire(args.avant)
        except OSError as e:
            raise ErreurUsage(f"fichier --avant illisible : {e}") from None
    if args.racine is not None and not os.path.isdir(args.racine):
        raise ErreurUsage(f"--racine n'est pas un dossier : {args.racine}")
    sonde = sonde_http if args.domaine == "eclaireur" and not args.sans_reseau else None
    try:
        return apres_ecriture(
            args.domaine,
            args.fichier,
            avant,
            racine=args.racine,
            sonde=sonde,
            motifs=motifs,
            interdits=zones,
        )
    except OSError as e:
        raise ErreurUsage(f"fichier illisible : {e}") from None


def _masquer_tout(valeur: Any, compiles: list[re.Pattern]) -> Any:
    if isinstance(valeur, str):
        return masquer(valeur, compiles)
    if isinstance(valeur, dict):
        return {k: _masquer_tout(v, compiles) for k, v in valeur.items()}
    if isinstance(valeur, list):
        return [_masquer_tout(v, compiles) for v in valeur]
    return valeur


def _verifier(args: argparse.Namespace) -> int:
    compiles = compiler_motifs(config.du_socle(CLE_MOTIFS))
    try:
        motifs, zones = _reglages(args.config)
        compiles = compiler_motifs(motifs)
        resultat = _juger(args, motifs, zones)
    except (ErreurUsage, ValueError) as e:
        print(masquer(f"diagnostics : {e}", compiles), file=sys.stderr)
        return 2
    code = 1 if resultat["avis"] else 0
    if args.json:
        sortie = _masquer_tout({"code": code, **resultat}, compiles)
        print(json.dumps(sortie, ensure_ascii=False, indent=2))
        return code
    texte = formater(resultat)
    if texte is None:
        quoi = (
            "aucun avis nouveau" if resultat["concerne"] else "non concerné, aucun avis"
        )
        texte = f"Diagnostic {resultat['domaine']} : {quoi} sur {resultat['fichier']}"
    print(masquer(texte, compiles))
    return code


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "diagnostics",
        help="le diagnostic propre au domaine d'une écriture : verifier (docs/diagnostics.md)",
        description=(
            "Le diagnostic propre au domaine (R74) : juriste, tresorier ou eclaireur. "
            "Seuls les écarts nouveaux d'une écriture sont rendus."
        ),
    )
    actions = p.add_subparsers(dest="action", required=True)
    aide = "juge un fichier écrit et rend ses seuls avis nouveaux"
    v = actions.add_parser("verifier", help=aide, description=aide)
    v.add_argument("fichier", help="le fichier écrit, lu sur le disque")
    v.add_argument("--domaine", help=f"le domaine : {', '.join(DOMAINES)}")
    v.add_argument(
        "--avant",
        help="le fichier qui porte le contenu d'avant l'écriture ; sans lui, un fichier neuf",
    )
    v.add_argument(
        "--racine",
        help="la racine des liens vers une note ; défaut : le dossier du fichier",
    )
    v.add_argument(
        "--sans-reseau",
        action="store_true",
        help="aucune sonde : les URL de l'Éclaireur ne sont pas jugées",
    )
    v.add_argument("--config", help=AIDE_CONFIG)
    v.add_argument(
        "--json", action="store_true", help="un seul objet JSON sur la sortie standard"
    )
    v.set_defaults(func=_verifier)
