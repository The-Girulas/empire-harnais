"""`empire observateur relire` : le rattrapage des clôtures et des « stale » par task_events.

Codes (docs/INTERFACES.md, § 3) : 0 tout est traité ; 1 une anomalie ou une panne sur un board
(le curseur reste avant elle) ; 2 erreur d'usage ou réglages illisibles.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from empire_harnais import config
from empire_harnais.observateur import reglages as R
from empire_harnais.observateur.lecteur import relire


def _relire(args: argparse.Namespace) -> int:
    try:
        reglages = config.charger(args.config)
        R.commande_hermes(reglages)  # vide : refusée ici, pas au premier geste
    except FileNotFoundError as e:
        print(f"observateur : {e}", file=sys.stderr)
        return 2
    except config.ReglagesInvalides as e:
        print(f"observateur : réglages refusés :\n{e}", file=sys.stderr)
        return 2
    rapports = relire(
        reglages, board=args.board, db=args.db, initialiser=args.initialiser
    )
    if args.json:
        print(json.dumps([asdict(r) for r in rapports], ensure_ascii=False, indent=2))
    else:
        for r in rapports:
            faits = (
                ", ".join(f"{k} {v}" for k, v in sorted(r.actions.items())) or "rien"
            )
            print(f"{r.board} : {r.lus} événements lus, curseur {r.curseur} ; {faits}")
            for ligne in ([r.anomalie] if r.anomalie else []) + r.erreurs:
                print(f"  {ligne}")
    return 1 if any(r.anomalie or r.erreurs for r in rapports) else 0


def register(sub: argparse._SubParsersAction) -> None:
    parser = sub.add_parser("observateur", help="l'observateur de fin de carte (B4)")
    actions = parser.add_subparsers(dest="action", required=True)
    p = actions.add_parser(
        "relire",
        help="rattrape les clôtures et les « stale » du Tableau (task_events, lecture seule)",
    )
    p.add_argument(
        "--config", default=None, help="empire.yaml (défaut : résolution du harnais)"
    )
    p.add_argument("--board", default=None, help="un seul board")
    p.add_argument("--db", default=None, help="la base de ce board (avec --board)")
    p.add_argument(
        "--initialiser",
        action="store_true",
        help="place le curseur en fin de table sans rien traiter (première mise en service)",
    )
    p.add_argument("--json", action="store_true", help="le rapport en JSON")
    p.set_defaults(func=_relire)
