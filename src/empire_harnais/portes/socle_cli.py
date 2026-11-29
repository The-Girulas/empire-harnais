"""`empire socle rapport | etat` : le socle vert, daté par jalon (R79, paquet L2 de la fin).

Une commande du module `portes`, posée par `cli.py` (le module `portes` n'a pas de `cli.py` :
il vit dans le plugin `empire`). La logique est celle de `portes/longcours.py`, appelée telle
quelle ; ce fichier ne fait que lire les arguments et dire le résultat.

- `rapport --jalon J --controles F.json --acquis F.json [--config]` : le rapport du socle, avec le
  dernier rapport pour précédent (le cliquet), écrit daté dans `long_cours.socle_rapports`,
  puis sa ligne au flux (`socle_rapport`, source `longcours`). Codes : 0 vert, 1 rouge, 2 refus
  ou erreur d'usage (rien n'est écrit).
- `etat [--jalon J] [--config] [--json]` : le dernier rapport et ce que la porte de clôture en
  dit au niveau `operation`. Codes : 0 la clôture passerait, 1 sinon, 2 erreur d'usage.

Lecture des seuls fichiers nommés et du dossier des rapports ; ni sous-processus, ni réseau.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.flux import ecrire
from empire_harnais.portes import longcours

ACCEPTE, REFUSE, USAGE = 0, 1, 2
NIVEAU_DE_L_ETAT = "operation"


class _Usage(Exception):
    """Une erreur d'usage : un fichier absent ou illisible, un réglage refusé."""


def _liste(chemin: str, option: str) -> list[Any]:
    try:
        donnees = json.loads(Path(chemin).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise _Usage(f"{option} illisible : {chemin} ({type(e).__name__})") from None
    if not isinstance(donnees, list):
        raise _Usage(f"{option} : une liste JSON est attendue")
    return donnees


def _reglages(chemin: str | None) -> dict[str, Any]:
    try:
        return config.charger(chemin)
    except (OSError, ValueError) as e:
        raise _Usage(f"réglages refusés : {e}") from None


def _rapport(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    controles = _liste(args.controles, "--controles")
    acquis = _liste(args.acquis, "--acquis")
    try:
        rapport = longcours.rapport_socle(
            jalon=args.jalon,
            controles=controles,
            acquis=acquis,
            maintenant=datetime.now(timezone.utc),
            reglages=reglages,
            precedent=longcours.dernier_rapport(reglages),
        )
        chemin = longcours.ecrire_rapport_socle(rapport, reglages)
    except (OSError, ValueError) as e:
        raise _Usage(str(e)) from None
    try:
        ecrire(longcours.evenement_socle(rapport), reglages)
    except (
        Exception
    ) as e:  # le rapport est écrit ; la ligne du flux manque, et on le dit
        print(f"socle : ligne du flux non écrite ({type(e).__name__})", file=sys.stderr)
    vert = rapport["vert"] is True
    print(f"socle {rapport['jalon']} : {'vert' if vert else 'rouge'} ({chemin})")
    for cle in ("rouges", "instables", "retires", "acquis_non_reverifies"):
        for nom in rapport.get(cle) or []:
            print(f"{cle} : {nom}")
    return ACCEPTE if vert else REFUSE


def _etat(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    try:
        rapports = longcours.rapports_socle(reglages, args.jalon)
        dernier = rapports[-1] if rapports else None
        precedent = rapports[-2] if len(rapports) > 1 else None
        manques = longcours.juger_socle(
            dernier, niveau=NIVEAU_DE_L_ETAT, reglages=reglages, precedent=precedent
        )
    except ValueError as e:
        raise _Usage(str(e)) from None
    if args.json:
        print(json.dumps({"rapport": dernier, "manques": manques}, ensure_ascii=False))
    else:
        if dernier is not None:
            couleur = "vert" if not manques else "rouge"
            print(
                f"dernier rapport : {dernier.get('jalon')} du {dernier.get('date')}, {couleur}"
            )
        for manque in manques:
            print(manque)
    return REFUSE if manques else ACCEPTE


def _jouer(action):
    def jouer(args: argparse.Namespace) -> int:
        try:
            return action(args)
        except _Usage as e:
            print(f"socle : {e}", file=sys.stderr)
            return USAGE

    return jouer


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "socle",
        help="le socle vert daté par jalon : rapport, etat (R79, docs/portes.md)",
    )
    actions = p.add_subparsers(dest="action", required=True)
    r = actions.add_parser("rapport", help="écrire le rapport daté du socle d'un jalon")
    r.add_argument("--jalon", required=True, help="le jalon du rapport")
    r.add_argument(
        "--controles", required=True, help="les contrôles, liste JSON {nom, statut}"
    )
    r.add_argument(
        "--acquis", required=True, help="les acquis, liste JSON {nom, reverifie}"
    )
    r.add_argument("--config", help="le fichier empire.yaml")
    r.set_defaults(func=_jouer(_rapport))
    e = actions.add_parser(
        "etat", help="le dernier rapport et le jugement de la clôture"
    )
    e.add_argument("--jalon", help="le jalon ; sinon tous")
    e.add_argument("--config", help="le fichier empire.yaml")
    e.add_argument(
        "--json", action="store_true", help="le rapport et les manques en JSON"
    )
    e.set_defaults(func=_jouer(_etat))
