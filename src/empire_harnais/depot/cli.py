"""`empire depot <action>` : regles, releve, preparer, controler, commit, envoyer.

Codes de sortie (docs/INTERFACES.md, § 3) : 0 accepté, 1 refusé, 2 erreur d'usage. Une ligne
par manque ; `--json` rend la même chose en JSON. Jamais une valeur de secret.
`envoyer` est le geste du pilote, à la première relève : aucun dépôt distant n'est créé ici.
"""

from __future__ import annotations

import argparse
import json
from typing import Any

from empire_harnais import config
from empire_harnais.depot import depot, regles, releve

ACCEPTE, REFUSE, USAGE = 0, 1, 2


PROFIL = "un seul profil (default, poste…)"


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("depot", help="La configuration de Hermes sous git (B2)")
    p.add_argument("--config", help="fichier empire.yaml (sinon l'ordre du chargeur)")
    actions = p.add_subparsers(dest="action_depot", required=True)
    _ajouter(actions, "regles", "Afficher les règles d'exclusion rendues", _regles, json_=False)
    _ajouter(actions, "releve", "Les secrets en clair des config.yaml, par profil", _releve)
    _ajouter(actions, "preparer", "Créer le dossier git, ses règles et ses crochets",
             lambda a: _rapport(a, depot.preparer))
    c = _ajouter(actions, "controler", "Ce que le prochain commit contiendrait, et ses refus",
                 lambda a: _rapport(a, depot.controler, profil=a.profil))
    c.add_argument("--profil", help=PROFIL)
    c = _ajouter(actions, "commit", "Scanner puis commettre (refus sur la moindre fuite)",
                 lambda a: _rapport(a, depot.commiter, a.message, profil=a.profil))
    c.add_argument("-m", "--message", required=True)
    c.add_argument("--profil", help=PROFIL)
    c = _ajouter(actions, "envoyer", "Scanner l'historique puis pousser (geste du pilote)",
                 lambda a: _rapport(a, depot.envoyer, a.distant, a.branche))
    c.add_argument("distant", help="le nom du dépôt distant (origin)")
    c.add_argument("--branche", help="la branche (sinon depot.branche)")


def _ajouter(actions, nom: str, aide: str, func, json_: bool = True) -> argparse.ArgumentParser:
    a = actions.add_parser(nom, help=aide)
    if json_:
        a.add_argument("--json", action="store_true")
    a.set_defaults(func=func)
    return a


def _reglages(args: argparse.Namespace) -> dict[str, Any] | None:
    try:
        return config.charger(args.config)
    except (OSError, ValueError) as exc:
        print(f"réglages illisibles : {exc}")
        return None


def _regles(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    print(regles.rendre(reglages), end="")
    return ACCEPTE


def _releve(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    constats = releve.relever(reglages)
    if args.json:
        print(json.dumps([c.en_dict() for c in constats], ensure_ascii=False))
    else:
        print("\n".join(releve.lignes(constats)))
    return REFUSE if constats else ACCEPTE


def _rapport(args: argparse.Namespace, action, *params, **options) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    rapport = action(reglages, *params, **options)
    if args.json:
        print(json.dumps(rapport.en_dict(), ensure_ascii=False))
    else:
        lignes = rapport.lignes()
        if rapport.accepte:
            n = len(rapport.fichiers)
            lignes.append("accepté" + (f" ({n} fichiers indexés)" if n else ""))
        print("\n".join(lignes))
    return ACCEPTE if rapport.accepte else REFUSE
