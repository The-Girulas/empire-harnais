"""`empire routines effet noter | prevoir`, `empire enlisement garde-fous` et `empire arrets
verifier` (paquets P2, L3 et V2-6).

Les deux commandes des routines d'Amadeus que déclarent les paquets de la fin. La logique est
celle de `routines/effet.py` et de `routines/enlisement.py`, appelée telle quelle.

- `routines effet noter <verdict|defaut> <statut> [--carte <id>] [--config]` : une ligne au flux,
  source `recette` (`effet.noter`). Codes : 0 écrit, 2 refusé (rien n'est écrit).
- `routines effet prevoir [--config] [--json]` : les fiches d'exception des dépassements prévus,
  posées dans le dossier d'état du profil orchestrateur (`effet.prevoir`). Code 0 ; 2 sur un
  réglage refusé.
- `enlisement garde-fous [--config] [--json]` : les garde-fous natifs de chaque profil exécutant,
  lus dans son `config.yaml` sous `chemins.hermes`, en lecture seule
  (`enlisement.verifier_profils`), puis, quand `hermes.compression` est posée, ses feuilles de
  compaction (`contexte.verifier_compaction`, V2-6, arbitrage 15). Codes : 0 sans écart, 1
  sinon, 2 sur un réglage refusé.

- `arrets verifier [--config]` : les réglages d'arrêt qui se bloquent, une ligne par conflit
  (`arrets.conflits`). Codes : 0 sans conflit, 1 sinon, 2 sur un réglage refusé.

Aucune commande de Hermes n'est lancée : `noter` écrit au flux, `prevoir` dans le dossier d'état.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config

ACCEPTE, REFUSE, USAGE = 0, 1, 2


def _reglages(chemin: str | None) -> dict[str, Any]:
    return config.charger(chemin)


def _noter(args: argparse.Namespace) -> int:
    from empire_harnais.routines import effet

    try:
        reglages = _reglages(args.config)
        chemin = effet.noter(reglages, args.sorte, args.statut, carte=args.carte)
    except (OSError, ValueError) as e:
        print(f"effet : {e}", file=sys.stderr)
        return USAGE
    print(f"noté : {args.sorte} {args.statut} ({chemin})")
    return ACCEPTE


def _prevoir(args: argparse.Namespace) -> int:
    from empire_harnais.routines import effet
    from empire_harnais.routines.etat import dossier_etat

    try:
        reglages = _reglages(args.config)
        hermes = config.valeur(
            reglages, "chemins.hermes", config.du_socle("chemins.hermes")
        )
        etat = dossier_etat(reglages, Path(str(hermes)).expanduser())
        fiches = effet.prevoir(reglages, etat)
    except (OSError, ValueError) as e:
        print(f"effet : {e}", file=sys.stderr)
        return USAGE
    if args.json:
        print(json.dumps(fiches, ensure_ascii=False))
    else:
        for fiche in fiches:
            print(
                f"fiche d'exception : {fiche['dimension']}, prévue le {fiche['date']} "
                f"(limite {fiche['limite']}) : {fiche['fiche']}"
            )
        print(f"effet : {len(fiches)} fiche(s) posée(s)")
    return ACCEPTE


def _configs_lues(reglages: dict[str, Any], profils: list[str]) -> dict[str, dict]:
    """Le `config.yaml` de chaque profil présent, lu en place (comme `verifier_profils`)."""
    import yaml

    from empire_harnais.flux import reglages as rg

    racine = Path(rg.dossier_hermes(reglages))
    lus = {}
    for profil in profils:
        fichier = racine / "profiles" / profil / "config.yaml"
        if fichier.is_file():
            lus[profil] = yaml.safe_load(fichier.read_text(encoding="utf-8")) or {}
    return lus


def _garde_fous(args: argparse.Namespace) -> int:
    from empire_harnais.routines import contexte, enlisement

    try:
        reglages = _reglages(args.config)
        rapport = enlisement.verifier_profils(reglages)
        lus = _configs_lues(reglages, list(rapport))
        for profil, ecarts in contexte.verifier_compaction(reglages, lus).items():
            rapport[profil] = rapport[profil] + ecarts
    except (OSError, ValueError) as e:
        print(f"enlisement : {e}", file=sys.stderr)
        return USAGE
    if args.json:
        print(json.dumps(rapport, ensure_ascii=False))
    else:
        for profil, ecarts in sorted(rapport.items()):
            print(f"{profil} : {len(ecarts)} écart(s)")
            for ecart in ecarts:
                print(f"  {ecart}")
    return REFUSE if any(rapport.values()) else ACCEPTE


def register(sub: argparse._SubParsersAction) -> None:
    """`empire routines effet noter | prevoir`."""
    p = sub.add_parser(
        "routines", help="les routines d'Amadeus : effet (docs/routines.md)"
    )
    routines = p.add_subparsers(dest="routine", required=True)
    e = routines.add_parser("effet", help="le briefing par l'effet : noter, prevoir")
    actions = e.add_subparsers(dest="action", required=True)
    n = actions.add_parser(
        "noter", help="noter un verdict ou un défaut au flux (source recette)"
    )
    n.add_argument("sorte", help="verdict ou defaut")
    n.add_argument("statut", help="accepte ou refuse (verdict) ; trouve (defaut)")
    n.add_argument("--carte", help="la carte du verdict ou du défaut")
    n.add_argument("--config", help="le fichier empire.yaml")
    n.set_defaults(func=_noter)
    v = actions.add_parser(
        "prevoir", help="poser les fiches d'exception des dépassements prévus"
    )
    v.add_argument("--config", help="le fichier empire.yaml")
    v.add_argument("--json", action="store_true", help="les fiches posées en JSON")
    v.set_defaults(func=_prevoir)


def register_enlisement(sub: argparse._SubParsersAction) -> None:
    """`empire enlisement garde-fous`, une branche de `cli.py` (le module est `routines`)."""
    p = sub.add_parser(
        "enlisement", help="l'enlisement qui agit : garde-fous (R34, docs/routines.md)"
    )
    actions = p.add_subparsers(dest="action", required=True)
    g = actions.add_parser(
        "garde-fous",
        help="les garde-fous natifs et la compaction de chaque profil exécutant, lus en place",
    )
    g.add_argument("--config", help="le fichier empire.yaml")
    g.add_argument("--json", action="store_true", help="les écarts par profil en JSON")
    g.set_defaults(func=_garde_fous)


def _verifier_arrets(args: argparse.Namespace) -> int:
    from empire_harnais.routines import arrets

    try:
        lignes = arrets.conflits(_reglages(args.config))
    except (OSError, ValueError) as e:
        print(f"arrets : {e}", file=sys.stderr)
        return USAGE
    print("\n".join(lignes))
    return REFUSE if lignes else ACCEPTE


def register_arrets(sub: argparse._SubParsersAction) -> None:
    """`empire arrets verifier`, une branche de `cli.py` (le module est `routines`)."""
    p = sub.add_parser(
        "arrets", help="la pile d'arrêt : les réglages qui se bloquent (EX-452)"
    )
    actions = p.add_subparsers(dest="action", required=True)
    v = actions.add_parser("verifier", help="un conflit par ligne ; 1 s'il y en a")
    v.add_argument("--config", help="le fichier empire.yaml")
    v.set_defaults(func=_verifier_arrets)
