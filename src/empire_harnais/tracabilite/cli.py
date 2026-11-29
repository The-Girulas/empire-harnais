"""`empire tracabilite <action>` : écarts, rejeu, tenir, revue (assembler, verifier, joindre).

Codes (docs/INTERFACES.md, § 3) : 0 accepté, 1 refusé, 2 erreur d'usage. Les réglages viennent
de `config.charger(args.config)`, lu à l'exécution.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from typing import Any

from empire_harnais import config

from . import lacunes as modele_ecarts
from . import rejeu as modele_rejeu
from . import revue

Action = Callable[[argparse.Namespace, dict[str, Any]], int]


def _json(objet: Any) -> str:
    return json.dumps(objet, ensure_ascii=False, indent=2)


def _mener(action: Action, args: argparse.Namespace, reglages: bool = True) -> int:
    try:
        return action(args, config.charger(args.config) if reglages else {})
    except (
        OSError,
        ValueError,
        KeyError,
    ) as erreur:  # ReglagesInvalides est une ValueError
        print(f"tracabilite : {erreur}", file=sys.stderr)
        return 2


def _lignes_expliquees(expliques: list[dict[str, str]]) -> list[str]:
    return [f"expliqué : {e['cle']} ({e['raison']})" for e in expliques]


def _ecarts(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    rapport = modele_ecarts.ecarts(reglages)
    cartes, exigences = rapport["cartes_sans_exigence"], rapport["exigences_sans_test"]
    if args.json:
        print(_json(rapport))
    else:
        for c in cartes:
            print(f"carte sans exigence : {c['board']}/{c['carte']}")
        for e in exigences:
            print(f"exigence sans test : {e}")
        for ligne in _lignes_expliquees(rapport["expliques"]):
            print(ligne)
        print(
            f"cartes sans exigence : {len(cartes)} ; exigences sans test : {len(exigences)}"
        )
    return 1 if cartes or exigences else 0


def _rejeu(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    rapport = modele_rejeu.rejouer(reglages)
    if args.json:
        print(_json(rapport))
    else:
        for e in rapport["ecarts"]:
            chemin = "/".join(e["chemin"])
            tenu = json.dumps(e["tenu"], ensure_ascii=False)
            calcule = json.dumps(e["calcule"], ensure_ascii=False)
            print(f"écart : {chemin} : tenu {tenu}, calculé {calcule}")
        for ligne in _lignes_expliquees(rapport["expliques"]):
            print(ligne)
        print(
            f"écarts : {len(rapport['ecarts'])} ; "
            f"lignes illisibles : {rapport['lignes_illisibles']}"
        )
    return 1 if rapport["ecarts"] else 0


def _tenir(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    print(modele_rejeu.tenir(reglages))
    return 0


def _pieces(brutes: list[str]) -> dict[str, list[str]]:
    pieces: dict[str, list[str]] = {}
    for brut in brutes:
        role, separateur, piece = brut.partition("=")
        if not separateur or not role or not piece:
            raise ValueError(f"--piece attend <rôle>=<pièce> : {brut}")
        pieces.setdefault(role, []).append(piece)
    return pieces


def _assembler(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    dossier = revue.assembler_revue(reglages, _pieces(args.piece), args.jalon)
    print(_json({"dossier": str(dossier)}) if args.json else dossier)
    return 0


def _verifier(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    rendu = revue.verifier_revue(args.dossier)
    print("paquet intact" if rendu["paquet_intact"] else "paquet altéré")
    for chemin in rendu["sources_changees"]:
        print(f"source changée : {chemin}")
    return 0 if rendu["paquet_intact"] and not rendu["sources_changees"] else 1


def _joindre(args: argparse.Namespace, reglages: dict[str, Any]) -> int:
    print(revue.joindre_reponse(args.dossier, args.reponse, reglages))
    return 0


def _feuille(
    sous: Any, nom: str, action: Action, aide: str, reglages: bool = True
) -> argparse.ArgumentParser:
    parser = sous.add_parser(nom, help=aide)
    parser.add_argument("--config", default=None, help="empire.yaml")
    parser.set_defaults(func=lambda a: _mener(action, a, reglages))
    return parser


def register(subparsers: Any) -> None:
    """Pose `empire tracabilite` et ses sous-commandes dans le parseur de l'outil."""
    racine = subparsers.add_parser(
        "tracabilite", help="écarts, rejeu du journal, paquet de revue à froid"
    )
    sous = racine.add_subparsers(dest="tracabilite_action", required=True)
    for nom, action, aide in (
        ("ecarts", _ecarts, "cartes sans exigence, exigences sans test"),
        ("rejeu", _rejeu, "compare l'état tenu à l'état recalculé"),
    ):
        _feuille(sous, nom, action, aide).add_argument("--json", action="store_true")
    _feuille(sous, "tenir", _tenir, "écrit l'état calculé au fichier de l'état tenu")
    revue_parser = sous.add_parser("revue", help="le paquet d'une revue d'intention")
    feuilles = revue_parser.add_subparsers(dest="revue_action", required=True)
    assembler = _feuille(feuilles, "assembler", _assembler, "assemble le paquet")
    assembler.add_argument("--jalon", required=True)
    assembler.add_argument("--piece", action="append", default=[], metavar="ROLE=PIECE")
    assembler.add_argument("--json", action="store_true")
    verifier = _feuille(feuilles, "verifier", _verifier, "vérifie un paquet", False)
    verifier.add_argument("dossier")
    joindre = _feuille(feuilles, "joindre", _joindre, "joint la réponse au paquet")
    joindre.add_argument("dossier")
    joindre.add_argument("reponse")
