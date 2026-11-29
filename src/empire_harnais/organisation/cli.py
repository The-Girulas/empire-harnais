"""`empire organisation` et `python -m empire_harnais.organisation` : envergure, recruter, regle,
skills, ledger, taille (V27-14).

Codes : 0 accepté, 1 refusé, 2 erreur d'usage. Un refus écrit chaque motif sur sa ligne de la
sortie d'erreur. Rien n'est écrit ni lancé.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais import organisation as org
from empire_harnais.decision.durees import lire_iso
from empire_harnais.organisation import reglages as rg

ACCEPTE, REFUSE, USAGE = 0, 1, 2


class _Usage(Exception):
    """Une erreur d'usage : un fichier introuvable, des réglages invalides, une heure illisible."""


def _reglages(chemin: str) -> dict[str, Any]:
    if not Path(chemin).is_file():
        raise _Usage(f"fichier de réglages introuvable : {chemin}")
    try:
        return config.charger(chemin)
    except config.ReglagesInvalides as e:
        raise _Usage(f"réglages invalides ({chemin}) :\n{e}") from e


def _refus(motifs: list[str]) -> int:
    for motif in motifs:
        print(motif, file=sys.stderr)
    return REFUSE if motifs else ACCEPTE


def _envergure(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    borne = rg.entier(reglages, rg.CLE_ENVERGURE)
    chef = rg.orchestrateur(reglages)
    comptes = org.envergure(reglages)
    for nom in [chef, *sorted(c for c in comptes if c != chef)]:
        print(f"{nom} : {len(comptes.get(nom, []))} / {borne}")
    return _refus(org.verifier_organisation(reglages))


def _recruter(args: argparse.Namespace) -> int:
    return _refus(org.recruter(_reglages(args.config), args.profil, args.chef))


def _regle(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    sortie = []
    for p in org.propositions(org.lire_coordinations(reglages), reglages):
        sortie.append({**p, "commande": org.commande_carte(p, reglages)})
    print(json.dumps(sortie, ensure_ascii=False, indent=2))
    return ACCEPTE


def _skills(args: argparse.Namespace) -> int:
    return _refus(org.verifier_skills(_reglages(args.config)))


def _ledger(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    maintenant = datetime.now(timezone.utc)
    if args.maintenant is not None:
        maintenant = lire_iso(args.maintenant)
        if maintenant is None:
            raise _Usage(
                f"--maintenant : un horodatage ISO à fuseau attendu ({args.maintenant})"
            )
    resultat = org.relire_ledger(args.ledger, reglages, maintenant)
    print(json.dumps(resultat, ensure_ascii=False, indent=2))
    return ACCEPTE


def _taille(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    motifs: list[str] = []
    for racine in args.racine:
        motifs += org.mesurer(racine, reglages)
    return _refus(motifs)


def _sous_commandes(sous: argparse._SubParsersAction) -> None:
    def _avec(nom: str, aide: str) -> argparse.ArgumentParser:
        p = sous.add_parser(nom, help=aide)
        p.add_argument("--config", required=True, help="le fichier empire.yaml")
        p.set_defaults(action=globals()[f"_{nom}"])
        return p

    _avec("envergure", "les subordonnés directs de chaque chef")
    r = _avec("recruter", "juger le recrutement d'un général neuf")
    r.add_argument("--profil", required=True, help="le profil du général neuf")
    r.add_argument("--chef", help="son chef ; sinon l'orchestrateur")
    _avec("regle", "les propositions de la règle de la Maréchale, en JSON")
    _avec("skills", "les clés de skills")
    ledger = _avec("ledger", "relire une copie du ledger du curateur")
    ledger.add_argument("--ledger", required=True, help="la copie du ledger")
    ledger.add_argument("--maintenant", help="l'heure de référence, ISO 8601 à fuseau")
    taille = _avec("taille", "la taille des fichiers et des fonctions")
    taille.add_argument(
        "--racine", required=True, action="append", help="un fichier ou un dossier"
    )


def _executer(args: argparse.Namespace) -> int:
    try:
        return int(args.action(args))
    except _Usage as e:
        print(f"erreur d'usage : {e}", file=sys.stderr)
        return USAGE
    except rg.Refus as e:
        print(str(e), file=sys.stderr)
        return REFUSE


def register(sous: argparse._SubParsersAction) -> None:
    """Pose la sous-commande `organisation` du point d'entrée `empire`."""
    p = sous.add_parser("organisation", help="l'organisation et le rendu (V2-7)")
    interne = p.add_subparsers(dest="sous_commande", required=True)
    _sous_commandes(interne)
    p.set_defaults(func=_executer)


def main(argv: list[str] | None = None) -> int:
    """Le point d'entrée ; rend le code du processus."""
    parseur = argparse.ArgumentParser(
        prog="python -m empire_harnais.organisation",
        description="L'organisation : envergure, recruter, regle, skills, ledger, taille.",
    )
    _sous_commandes(parseur.add_subparsers(dest="sous_commande", required=True))
    try:
        args = parseur.parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else USAGE
    return _executer(args)
