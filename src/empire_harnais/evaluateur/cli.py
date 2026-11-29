"""`empire evaluateur <action>` : usage, sorties, evaluer (paquet E, R45 et R46).

Codes de sortie : 0 accepté, 1 refusé, 2 erreur d'usage. Avec `--json`, la sortie standard est un
seul document JSON. Rien ne se lance ici : ni Hermes, ni modèle. `evaluer` recommande seulement
et rend 1 si un `config.yaml` de Hermes a changé pendant l'évaluation.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.evaluateur import selection as se
from empire_harnais.evaluateur import usage as us
from empire_harnais.flux.ecrire import EvenementRefuse, ecrire

ACCEPTE, REFUSE, USAGE = 0, 1, 2


def _erreur(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE


def _reglages(args: argparse.Namespace) -> dict[str, Any]:
    return config.charger(args.config)


def _date(texte: str, nom: str) -> datetime:
    try:
        moment = datetime.fromisoformat(texte)
    except ValueError as exc:
        raise ValueError(f"{nom} : date ISO 8601 attendue, pas {texte!r}") from exc
    if moment.tzinfo is None:
        raise ValueError(f"{nom} : le fuseau horaire manque dans {texte!r}")
    return moment


def _lire_json(chemin: str, nom: str) -> Any:
    try:
        return json.loads(Path(chemin).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"{nom} {chemin} : illisible ({exc})") from exc


def _maintenant() -> datetime:
    return datetime.now().astimezone()


def _sortir(args: argparse.Namespace, document: Any, lignes: list[str]) -> None:
    if args.json:
        print(json.dumps(document, ensure_ascii=False))
    else:
        for ligne in lignes:
            print(ligne)


def _annoncer(args: argparse.Namespace, ligne: str) -> None:
    """Un fichier écrit : sur la sortie standard, ou sur l'erreur si elle porte le JSON."""
    print(ligne, file=sys.stderr if args.json else sys.stdout)


def cmd_usage(args: argparse.Namespace) -> int:
    try:
        reglages = _reglages(args)
        debut, fin = _date(args.debut, "--debut"), _date(args.fin, "--fin")
        rapport = us.rapport_usage(
            reglages, debut=debut, fin=fin, maintenant=_maintenant()
        )
    except (OSError, ValueError) as exc:
        return _erreur(str(exc))
    total = rapport["usage"]["total"]
    lignes = [
        f"{total['appels']} appels, {total['tokens_entree']} jetons en entrée, "
        f"{total['tokens_sortie']} en sortie, {total['cout_usd']} USD",
        f"semaine complète : {'oui' if rapport['semaine_complete'] else 'non'}",
    ]
    concorde = rapport["recoupement"]["concorde"]
    lignes.append(
        "recoupement : "
        + ("non recoupé" if concorde is None else "concorde" if concorde else "écart")
    )
    if args.ecrire:
        try:
            chemin = us.ecrire_rapport_usage(rapport, reglages)
            ecrire(us.evenement_usage(rapport), reglages)
        except (OSError, EvenementRefuse) as exc:
            print(f"écriture refusée : {exc}", file=sys.stderr)
            return REFUSE
        _annoncer(args, f"écrit : {chemin}")
    _sortir(args, rapport, lignes)
    return ACCEPTE


def cmd_sorties(args: argparse.Namespace) -> int:
    try:
        reglages = _reglages(args)
        avant = se.charger_index(reglages, args.avant)
        apres = se.charger_index(reglages, args.apres)
    except (OSError, ValueError) as exc:
        return _erreur(str(exc))
    modeles = se.sorties(avant, apres)
    _sortir(args, modeles, modeles)
    return ACCEPTE


def _taux_du_banc(brut: Any) -> dict[str, Any]:
    """Un modèle vers son taux de réussite : un nombre, null, ou un objet `taux_reussite`."""
    if not isinstance(brut, dict):
        raise ValueError("--banc : un objet modèle vers taux est attendu")
    return {
        m: (v.get("taux_reussite") if isinstance(v, dict) else v)
        for m, v in brut.items()
    }


def cmd_evaluer(args: argparse.Namespace) -> int:
    try:
        reglages = _reglages(args)
        rapport_usage = _lire_json(args.usage, "--usage")
        if not isinstance(rapport_usage, dict) or "usage" not in rapport_usage:
            raise ValueError(f"--usage {args.usage} : ce n'est pas un rapport d'usage")
        index = se.charger_index(reglages, args.index)
        banc = _taux_du_banc(_lire_json(args.banc, "--banc")) if args.banc else None
        rapport = se.evaluer(
            sortie=args.sortie,
            index=index,
            rapport=rapport_usage,
            reglages=reglages,
            maintenant=_maintenant(),
            banc=banc,
        )
    except (OSError, ValueError, KeyError) as exc:
        return _erreur(str(exc))
    if args.ecrire:
        try:
            chemin = se.ecrire_rapport_evaluation(rapport, reglages)
            plan = se.ecrire_plan_rejeu(rapport["rejeu"], reglages)
            ecrire(se.evenement_evaluation(rapport), reglages)
        except (OSError, EvenementRefuse) as exc:
            print(f"écriture refusée : {exc}", file=sys.stderr)
            return REFUSE
        _annoncer(args, f"écrit : {chemin}")
        _annoncer(args, f"écrit : {plan}")
    inchangees = rapport["configs"]["inchangees"]
    retenues = [
        t
        for t, r in rapport["recommandations"].items()
        if r["recommande"] == args.sortie
    ]
    _sortir(
        args,
        rapport,
        [
            f"{args.sortie} recommandé pour : {', '.join(retenues) or 'aucun type'}",
            "config.yaml inchangés"
            if inchangees
            else "config.yaml CHANGÉS pendant l'évaluation",
        ],
    )
    return ACCEPTE if inchangees else REFUSE


def _commun(analyseur: argparse.ArgumentParser) -> None:
    analyseur.add_argument(
        "--config", help="empire.yaml à lire (défaut : résolution du harnais)"
    )
    analyseur.add_argument("--json", action="store_true", help="sortie JSON")


def register(sub: argparse._SubParsersAction) -> None:
    racine = sub.add_parser(
        "evaluateur", help="l'usage réel et l'évaluation d'une sortie de modèle"
    )
    actions = racine.add_subparsers(dest="action", required=True)

    p = actions.add_parser("usage", help="le rapport d'usage réel d'une fenêtre")
    p.add_argument("--debut", required=True, help="début ISO 8601 avec fuseau")
    p.add_argument("--fin", required=True, help="fin ISO 8601 avec fuseau, exclue")
    p.add_argument(
        "--ecrire", action="store_true", help="écrire le rapport et l'événement"
    )
    _commun(p)
    p.set_defaults(func=cmd_usage)

    p = actions.add_parser("sorties", help="les modèles que le nouvel index ajoute")
    p.add_argument("--avant", required=True, help="l'index précédent")
    p.add_argument("--apres", required=True, help="le nouvel index")
    _commun(p)
    p.set_defaults(func=cmd_sorties)

    p = actions.add_parser(
        "evaluer", help="évaluer une sortie de modèle (recommandation seule)"
    )
    p.add_argument(
        "--sortie", required=True, help="le modèle, tel que l'index le nomme"
    )
    p.add_argument("--usage", required=True, help="le rapport d'usage (JSON)")
    p.add_argument("--index", help="l'index (défaut : modeles.selection.index.fichier)")
    p.add_argument(
        "--banc", help="les taux de réussite du banc (JSON, modèle vers taux)"
    )
    p.add_argument(
        "--ecrire",
        action="store_true",
        help="écrire le rapport, le plan et l'événement",
    )
    _commun(p)
    p.set_defaults(func=cmd_evaluer)
