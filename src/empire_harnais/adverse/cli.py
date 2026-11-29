"""R-9 : `empire adverse etat|dossier|consigne`."""

from __future__ import annotations

import argparse
import json
import sys
from functools import partial
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.controle._commun import masquer, motifs

from .commun import Refus
from .consigne import consigne
from .dossier import dossier
from .etat import etat
from .reglages import schema


class _Usage(Exception):
    pass


def _show(chemin: str) -> dict:
    try:
        donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise _Usage(f"--show : fichier introuvable : {chemin}") from None
    except (OSError, UnicodeDecodeError, ValueError):
        raise _Usage(f"--show : JSON illisible : {chemin}") from None
    task = donnees.get("task") if isinstance(donnees, dict) else None
    if (
        not isinstance(task, dict)
        or not isinstance(task.get("id"), str)
        or not task["id"]
    ):
        raise _Usage(f"--show : task.id absent : {chemin}")
    return donnees


def _faire(action: str, args: argparse.Namespace, reglages: dict) -> Any:
    if action == "etat":
        return etat(_show(args.show), reglages)
    if action == "dossier":
        donnees = _show(args.show)
        return {"carte": donnees["task"]["id"], "dossier": dossier(donnees, reglages)}
    return {"role": args.role, "consigne": consigne(args.role, reglages)}


def _emettre(objet: Any, compiles: list, erreur: bool = False) -> None:
    texte = masquer(json.dumps(objet, ensure_ascii=False, indent=2), compiles)
    print(texte, file=sys.stderr if erreur else sys.stdout)


def _mener(action: str, args: argparse.Namespace) -> int:
    compiles = motifs({})
    try:
        res = config.charger_detail(args.config, schema=schema())
        if res.erreurs:
            raise _Usage(" ; ".join(e.ligne() for e in res.erreurs))
        compiles = motifs(res.reglages)
        objet = _faire(action, args, res.reglages)
    except Refus as refus:
        _emettre({"refus": str(refus)}, compiles)
        return 1
    except (_Usage, ValueError, OSError, KeyError) as e:
        _emettre({"erreur": str(e)}, compiles, erreur=True)
        return 2
    _emettre(objet, compiles)
    return 0


def register(sous: Any) -> None:
    p = sous.add_parser("adverse", help="la revue adverse des cartes sensibles (R36)")
    actions = p.add_subparsers(dest="action", required=True)
    for nom in ("etat", "dossier"):
        q = actions.add_parser(nom)
        q.add_argument("--show", required=True)
        q.add_argument("--config")
        q.set_defaults(func=partial(_mener, nom))
    q = actions.add_parser("consigne")
    q.add_argument("--role", required=True)
    q.add_argument("--config")
    q.set_defaults(func=partial(_mener, "consigne"))
