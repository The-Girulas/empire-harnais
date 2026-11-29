"""`empire irreversible table|juger` : la table des classes, et le jugement d'un appel à blanc.

`juger` ne fait rien : il dit ce que le crochet rendrait pour cet outil et ce profil, sans
écrire au flux ni prendre le verrou des plafonds. Codes : 0 permis, 1 refusé, 2 erreur d'usage
(docs/INTERFACES.md, § 3).
"""

from __future__ import annotations

import argparse
import json
from typing import Any

from empire_harnais import config
from empire_harnais.irreversible.crochets import juger
from empire_harnais.irreversible.table import Table


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "irreversible", help="classes d'action irréversibles et leurs approbateurs (B5)"
    )
    actions = p.add_subparsers(dest="action", required=True)
    t = actions.add_parser("table", help="montre la table des classes et ses problèmes")
    t.add_argument(
        "--config", default=None, help="empire.yaml (défaut : résolution du harnais)"
    )
    t.add_argument("--json", action="store_true")
    t.set_defaults(func=_table)
    j = actions.add_parser("juger", help="juge un appel sans rien exécuter")
    j.add_argument("outil", help="nom de l'outil Hermes")
    j.add_argument(
        "--profil",
        default=None,
        help="profil de la séance (défaut : celui du contexte)",
    )
    j.add_argument(
        "--config", default=None, help="empire.yaml (défaut : résolution du harnais)"
    )
    j.add_argument("--json", action="store_true")
    j.set_defaults(func=_juger)


def _charger(args: argparse.Namespace) -> dict[str, Any] | None:
    try:
        return config.charger(args.config)
    except FileNotFoundError as exc:
        print(f"erreur : {exc}")
        return None
    except config.ReglagesInvalides as exc:
        print(f"erreur : {exc}")
        return None


def _table(args: argparse.Namespace) -> int:
    reglages = _charger(args)
    if reglages is None:
        return 2
    table = Table.depuis_reglages(reglages)
    profils = sorted(p for p in table.generaux if table.sans_porte(p))
    donnees = {
        "classes": [c.en_dict() for c in table.classes],
        "sans_porte": {p: sorted(table.sans_porte(p)) for p in profils},
        "problemes": table.problemes(),
    }
    if args.json:
        print(json.dumps(donnees, ensure_ascii=False, indent=2))
    else:
        for c in table.classes:
            quoi = ", ".join(c.outils + c.motifs) or "aucun outil"
            print(f"{c.nom} : {c.nature}, approbateur {c.approbateur} ({quoi})")
        for p in profils:
            print(f"sans porte pour {p} : {', '.join(sorted(table.sans_porte(p)))}")
        for probleme in donnees["problemes"]:
            print(f"problème : {probleme}")
    return 1 if donnees["problemes"] else 0


def _juger(args: argparse.Namespace) -> int:
    reglages = _charger(args)
    if reglages is None:
        return 2
    verdict = juger(
        args.outil, {}, reglages=reglages, profil=args.profil, ecrire_flux=False
    )
    if args.json:
        print(json.dumps(verdict.en_dict(), ensure_ascii=False))
    else:
        ligne = f"{verdict.statut} : {args.outil}"
        if verdict.classe:
            ligne += f" (classe {verdict.classe})"
        print(ligne)
        if verdict.message:
            print(verdict.message)
    return 0 if verdict.permis else 1
