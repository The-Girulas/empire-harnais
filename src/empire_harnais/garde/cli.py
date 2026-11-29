"""`empire garde <action>` : 0 accepté, 1 refusé, 2 erreur d'usage (docs/INTERFACES.md § 3).

Exception voulue : `empire garde crochet-claude` rend 2 sur un refus, seul code que
Claude Code lit comme un blocage (https://code.claude.com/docs/en/hooks, « Exit code 2 »).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shlex
import sys
from typing import Any

from empire_harnais.garde import adaptateurs, autorisations
from empire_harnais.garde.analyse import analyser_bash
from empire_harnais.garde.reglages import (
    Reglages,
    charger_fichier,
    charger_ou_defauts,
    construire,
)
from empire_harnais.garde.regles import Action, Verdict, verifier


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "garde", help="Le garde de la cible explicite (écritures en production)"
    )
    p.add_argument(
        "--config",
        help="fichier empire.yaml (sinon l'ordre de config.chemin_par_defaut)",
    )
    actions = p.add_subparsers(dest="action_garde", required=True)

    c = actions.add_parser(
        "crochet-claude", help="Crochet PreToolUse de Claude Code (JSON sur stdin)"
    )
    c.set_defaults(func=_crochet)

    h = actions.add_parser("hermes", help="Juger puis lancer `hermes <argv>`")
    h.add_argument("--a-blanc", action="store_true", help="juger sans lancer hermes")
    h.add_argument("--json", action="store_true")
    h.add_argument(
        "argv", nargs=argparse.REMAINDER, help="-- puis les arguments de hermes"
    )
    h.set_defaults(func=_hermes)

    ch = actions.add_parser(
        "verifier-chemin", help="Une écriture sur ces chemins serait-elle permise ?"
    )
    ch.add_argument("chemins", nargs="+")
    ch.add_argument("--json", action="store_true")
    ch.set_defaults(func=_chemins)

    b = actions.add_parser(
        "verifier-bash", help="Cette commande Bash serait-elle permise ?"
    )
    b.add_argument("commande")
    b.add_argument("--cwd", default=None)
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=_bash)

    k = actions.add_parser(
        "carte", help="Une carte de ce board peut-elle aller à ce profil ?"
    )
    k.add_argument("board")
    k.add_argument("assigne")
    k.add_argument("--json", action="store_true")
    k.set_defaults(func=_carte)

    a = actions.add_parser(
        "autorisations", help="Les autorisations : valides, échues, rejetées"
    )
    a.add_argument("--json", action="store_true")
    a.set_defaults(func=_autorisations)

    e = actions.add_parser(
        "etat",
        help="L'état des profils en service (empreintes, avant et après un geste)",
    )
    e.add_argument("--sortie", help="écrire le relevé JSON dans ce fichier")
    e.add_argument("--comparer", help="relevé d'avant : 0 identique, 1 des écarts")
    e.add_argument(
        "--detail", action="store_true", help="l'empreinte de chaque fichier"
    )
    e.add_argument("--json", action="store_true")
    e.set_defaults(func=_etat)


def _reg(args: argparse.Namespace) -> Reglages:
    if not getattr(args, "config", None):
        return construire(None)
    reglages, avertissement = charger_ou_defauts(args.config)
    if avertissement:
        print(f"Garde : {avertissement}.", file=sys.stderr)
    return construire(reglages)


def _rendre(verdict: Verdict, en_json: bool) -> int:
    if en_json:
        print(json.dumps(verdict.en_dict(), ensure_ascii=False, indent=2))
    elif verdict.accepte:
        print(
            "Accepté."
            + (
                f" Autorisation : {', '.join(verdict.autorisations)}."
                if verdict.autorisations
                else ""
            )
        )
    else:
        print("\n".join(verdict.lignes()))
    return 0 if verdict.accepte else 1


def _crochet(args: argparse.Namespace) -> int:
    reglages: Any = charger_ou_defauts(args.config)[0] if args.config else None
    code, message = adaptateurs.crochet_claude(sys.stdin.read(), reglages)
    if message:
        print(message, file=sys.stderr)
    return code


def _hermes(args: argparse.Namespace) -> int:
    argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
    code, verdict = adaptateurs.enrober_hermes(
        argv, _reg(args), executer=not args.a_blanc
    )
    if not verdict.accepte or args.a_blanc:
        _rendre(verdict, args.json)
    return code


def _chemins(args: argparse.Namespace) -> int:
    actions = [
        Action("ecriture", chemin=c, detail="verifier-chemin") for c in args.chemins
    ]
    return _rendre(verifier(actions, _reg(args)), args.json)


def _bash(args: argparse.Namespace) -> int:
    reg = _reg(args)
    actions = analyser_bash(args.commande, args.cwd or os.getcwd(), reg)
    return _rendre(verifier(actions, reg), args.json)


def _carte(args: argparse.Namespace) -> int:
    return _rendre(
        adaptateurs.verifier_carte(args.board, args.assigne, _reg(args)), args.json
    )


def _autorisations(args: argparse.Namespace) -> int:
    reg = _reg(args)
    lues, rejets = autorisations.charger(reg.dossier_autorisations)
    maintenant = dt.datetime.now().astimezone()
    rangees = [
        {"fiche": a.fiche, "fichier": a.fichier, "cibles": list(a.cibles),
         "echeance": a.echeance.isoformat(), "valide": a.valide(maintenant),
         "commandes": [shlex.join(c) for c in a.commandes]}
        for a in lues
    ]  # fmt: skip
    if args.json:
        print(
            json.dumps(
                {"autorisations": rangees, "rejets": rejets},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    if not rangees and not rejets:
        print(f"Aucune autorisation dans {reg.dossier_autorisations}.")
    for r in rangees:
        etat = "valide" if r["valide"] else "échue"
        borne = "".join(f" ; seulement : {c}" for c in r["commandes"])
        print(
            f"{r['fiche']} : {etat} jusqu'au {r['echeance']} "
            f"({', '.join(r['cibles'])}){borne}"
        )
    for fichier, raison in rejets:
        print(f"Rejetée : {fichier} ({raison})")
    return 0


def _etat(args: argparse.Namespace) -> int:
    """Le relevé exige des réglages lus : sans la liste des secrets, il n'ouvre rien."""
    from empire_harnais.garde import etat

    try:
        reglages = charger_fichier(args.config)
    except Exception as e:  # fichier absent, invalide, chargeur en panne
        print(f"Garde : réglages illisibles, relevé refusé ({e}).", file=sys.stderr)
        return 2
    if args.sortie:
        refus = verifier(
            Action("ecriture", chemin=args.sortie, detail="etat"), construire(reglages)
        )
        if not refus.accepte:
            print("\n".join(refus.lignes()))
            return 1
    releve = etat.relever(reglages, detail=args.detail)
    if args.sortie:
        with open(args.sortie, "w", encoding="utf-8") as f:
            json.dump(releve, f, ensure_ascii=False, indent=2)
            f.write("\n")
    if args.comparer:
        with open(args.comparer, encoding="utf-8") as f:
            ecarts = etat.comparer(json.load(f), releve)
        print("\n".join(ecarts) if ecarts else "État identique au relevé d'avant.")
        return 1 if ecarts else 0
    if args.json:
        print(json.dumps(releve, ensure_ascii=False, indent=2))
    elif not args.sortie:
        for p, fiche in releve["profils"].items():
            for nom, el in fiche["elements"].items():
                print(f"{p} : {nom} {el.get('sha256', el['type'])[:16]}")
    return 0
