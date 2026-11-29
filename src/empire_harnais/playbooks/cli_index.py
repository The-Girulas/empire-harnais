"""`empire playbooks index` et `empire playbooks installer` (V2-8, V28-16).

`index --source D (--sortie D | --verifier F)` écrit le skill d'index des playbooks, ou dit sa
dérive (0, ou 1 sur une dérive). `installer [--source D] [--vers D] [--executer] [--json]` copie
les playbooks du harnais vers le dossier de l'instance (0, ou 1 sur un refus). Une erreur d'usage
rend 2.
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.playbooks import index, installer

ERREURS = (OSError, ValueError, KeyError, yaml.YAMLError)


def register(actions: Any) -> None:
    i = actions.add_parser(
        "index", help="écrit le skill d'index des playbooks, ou vérifie sa dérive"
    )
    i.add_argument("--source", required=True, help="le dossier des playbooks")
    sortie = i.add_mutually_exclusive_group(required=True)
    sortie.add_argument("--sortie", help="le dossier du skill à écrire (SKILL.md)")
    sortie.add_argument("--verifier", metavar="FICHIER", help="le SKILL.md à comparer")
    i.set_defaults(func=_index)

    n = actions.add_parser(
        "installer", help="copie les playbooks du harnais vers le dossier de l'instance"
    )
    n.add_argument("--source", help="le dossier source (défaut : playbooks.source)")
    n.add_argument("--vers", help="le dossier d'arrivée (défaut : playbooks.dossier)")
    n.add_argument(
        "--executer", action="store_true", help="écrit ; sans lui, un plan seul"
    )
    n.add_argument("--json", action="store_true")
    n.set_defaults(func=_installer)


def _erreur(message: str) -> int:
    print(f"erreur : {message}", file=sys.stderr)
    return 2


def _index(args: argparse.Namespace) -> int:
    try:
        reglages = config.charger()
        if args.sortie:
            print(index.ecrire_skill(args.source, args.sortie, reglages))
            return 0
        ecarts = index.ecarts(args.source, args.verifier)
    except ERREURS as e:
        return _erreur(str(e))
    for ligne in ecarts:
        print(ligne)
    print("l'index a dérivé" if ecarts else "l'index est à jour")
    return 1 if ecarts else 0


def _installer(args: argparse.Namespace) -> int:
    try:
        actions = installer.installer(
            config.charger(),
            source=args.source,
            destination=args.vers,
            executer=args.executer,
        )
    except ERREURS as e:
        return _erreur(str(e))
    refus = any(a.sorte == "refus" for a in actions)
    if args.json:
        corps = [
            {"playbook": a.playbook, "sorte": a.sorte, "motif": a.motif}
            for a in actions
        ]
        print(
            json.dumps(
                {
                    "accepte": not refus,
                    "execute": args.executer and not refus,
                    "actions": corps,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for a in actions:
            print(f"{a.playbook} : {a.sorte}" + (f" ({a.motif})" if a.motif else ""))
        if refus:
            print("refusé : rien n'est écrit")
        elif not args.executer:
            print("plan seul : rien n'est écrit (--executer pour installer)")
    return 1 if refus else 0
