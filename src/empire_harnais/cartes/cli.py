"""`empire cartes <action>` (J2, B1, M3 et M9 ; C9 de J3) : neuf actions qui lisent une copie de
base, un fichier `show` ou une fiche, forment le corps d'une carte, ou relient une fiche à ses
générateurs, sans rien lancer (docs/cartes.md).

`squelette` et `relier` (C9) : le lien d'une fiche de décision aux sorties brutes de ses
générateurs se tire des fichiers par `squelette`, avant la proposante, et se repose sur sa fiche
par `relier`, après elle (`decision/squelette.py`).

Codes (docs/INTERFACES.md, § 3) : 0 accepté, 1 refusé, 2 erreur d'usage ; `p3` rend 0
« ouverte », 1 « fermée », 3 « non jugée sous D2 ». Au code 0, la sortie standard est un seul
document JSON. Sortie et erreur passent le masque de `secrets.motifs`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
from collections.abc import Callable
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config, decision
from empire_harnais.banc.cas import empreinte_dossier
from empire_harnais.controle._commun import RefusControle, masquer, motifs
from empire_harnais.decision import squelette
from empire_harnais.decision.durees import lire_iso

from . import aveugle, continuation, plaidoyer, revues, verdicts
from .commun import (
    ErreurUsage,
    Refus,
    ecrire_neuf,
    lire_json,
    lire_table,
    octets_json,
    ouvrir_copie,
    verifier_cible,
)

Action = Callable[[argparse.Namespace, dict[str, Any]], tuple[int, Any]]
# Les codes de `p3`, un par verdict de `decision.juger_p3` (M9-2).
CODES_P3 = {"ouverte": 0, "fermée": 1, "non jugée sous D2": 3}
CONFIG = "empire.yaml ; sans lui, l'ordre de config.charger ($EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml)"


def _emettre(objet: Any, compiles: list, erreur: bool = False) -> None:
    texte = masquer(json.dumps(objet, ensure_ascii=False, indent=2), compiles)
    print(texte, file=sys.stderr if erreur else sys.stdout)


def _mener(action: Action, args: argparse.Namespace) -> int:
    compiles = motifs({})
    try:
        reglages = config.charger(args.config)
        compiles = motifs(reglages)
        code, objet = action(args, reglages)
    except (Refus, RefusControle, squelette.RefusLien) as refus:
        _emettre({"refus": str(refus)}, compiles)
        return 1
    except (ErreurUsage, squelette.UsageLien) as erreur:
        _emettre({"erreur": str(erreur)}, compiles, erreur=True)
        return 2
    except (OSError, ValueError, KeyError, yaml.YAMLError, sqlite3.Error) as erreur:
        _emettre(
            {"erreur": f"{type(erreur).__name__} : {erreur}"}, compiles, erreur=True
        )
        return 2
    _emettre(objet, compiles)
    return code


def _ecrire(
    chemin: str, option: str, octets: bytes, reglages: dict, copie: str | None = None
) -> str:
    """Écrit `octets` à un chemin neuf (ou déjà identique) ; rend leur SHA-256."""
    if not verifier_cible(chemin, option, octets, reglages, copie):
        ecrire_neuf(chemin, octets)
    return hashlib.sha256(octets).hexdigest()


def _graine(texte: str) -> int:
    try:
        return int(texte)
    except ValueError:
        raise ErreurUsage("--graine : un entier attendu") from None


# ---------------------------------------------------------------- les actions


def _verdicts_banc(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    version = Path(args.version)
    if not version.is_dir():
        raise ErreurUsage(f"--version : dossier de doctrine absent : {version}")
    with ouvrir_copie(args.db, reglages) as con:
        comptes, lus = verdicts.lire_verdicts(con, empreinte_dossier(version), reglages)
    octets = octets_json(lus, trier=True)
    sha = _ecrire(args.sortie, "--sortie", octets, reglages, args.db)
    return 0, {**comptes, "sortie": args.sortie, "sha256": sha}


def _aveugle_corps(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    if len(args.version or []) != 2:
        raise ErreurUsage(
            f"--version : exactement deux attendues, {len(args.version or [])} données"
        )
    graine = _graine(args.graine)
    if os.path.abspath(args.corps) == os.path.abspath(args.correspondance):
        raise ErreurUsage(
            "--corps et --correspondance : deux fichiers distincts attendus"
        )
    demande, sources, textes = aveugle.lire_corps(args)
    corps, correspondance = aveugle.former_corps(
        demande, sources, textes, graine, reglages
    )
    table = aveugle.table_de_correspondance(args.version, correspondance, graine)
    octets_corps, octets_table = octets_json(corps), octets_json(table)
    deja_corps = verifier_cible(args.corps, "--corps", octets_corps, reglages)
    deja_table = verifier_cible(
        args.correspondance, "--correspondance", octets_table, reglages
    )
    if not deja_corps:
        ecrire_neuf(args.corps, octets_corps)
    if not deja_table:
        ecrire_neuf(args.correspondance, octets_table)
    sha = hashlib.sha256(octets_corps).hexdigest()
    return 0, {
        "corps": args.corps,
        "sha256": sha,
        "correspondance": args.correspondance,
    }


def _aveugle_departage(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    show = lire_json(args.show, "--show")
    if not isinstance(show, dict):
        raise ErreurUsage(
            "--show : une table attendue (hermes kanban show <id> --json)"
        )
    table = aveugle.lire_correspondance(args.correspondance)
    return 0, aveugle.departage(show, table, reglages)


def _plaidoyer_corps(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    corps, assignee = plaidoyer.former_corps(
        lire_table(args.fiche, "--fiche"), reglages
    )
    sha = _ecrire(args.corps, "--corps", octets_json(corps), reglages)
    return 0, {"assignee": assignee, "corps": args.corps, "sha256": sha}


def _continuation(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    fiche = lire_table(args.fiche, "--fiche")
    p3 = lire_json(args.p3, "--p3")
    show = lire_json(args.show, "--show")
    if not isinstance(p3, dict):
        raise ErreurUsage("--p3 : une table {empreinte, heure} attendue")
    if not isinstance(show, dict):
        raise ErreurUsage(
            "--show : une table attendue (hermes kanban show <id> --json)"
        )
    return continuation.juger(fiche, p3, show)


def _historique_revues(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    with ouvrir_copie(args.db, reglages) as con:
        comptes, retenues = revues.lire_revues(con, reglages)
    verdict = revues.choisir(retenues, args.revue)
    sha = _ecrire(args.sortie, "--sortie", octets_json(verdict), reglages, args.db)
    rendu = {**comptes, "revue": verdict["revue"], "sortie": args.sortie}
    return 0, {**rendu, "sha256": sha}


def _horloge(texte: str | None) -> Callable[[], datetime]:
    """L'horloge de `p3` : fixée à `--maintenant`, ou à l'heure courante en UTC sans elle."""
    if texte is None:
        moment = datetime.now(timezone.utc)
    else:
        moment = lire_iso(texte)
        if moment is None:
            raise ErreurUsage(
                "--maintenant : une date ISO 8601 à fuseau attendue (2026-11-12T10:00:00Z)"
            )
    return lambda: moment


def _p3(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    horloge = _horloge(args.maintenant)
    fiche = lire_table(args.fiche, "--fiche")
    base = Path(args.fiche).expanduser().parent  # les sorties relatives (HQ-7)
    try:
        rendu = decision.juger_p3(fiche, reglages, horloge=horloge, base=base)
    except (TypeError, AttributeError) as erreur:
        raise ErreurUsage(
            f"--fiche : un champ de forme inattendue ({type(erreur).__name__}) : {args.fiche}"
        ) from None
    return CODES_P3[rendu["verdict"]], rendu


def _iso(valeur: Any) -> str:
    """Une date ou une heure lue d'une fiche YAML, en son texte ISO pour un JSON."""
    if isinstance(valeur, (date, datetime)):
        return valeur.isoformat()
    raise ErreurUsage(
        f"une valeur de type {type(valeur).__name__} n'a pas de forme JSON ; "
        "une sortie .yaml attendue"
    )


def _octets_fiche(objet: Any, chemin: str) -> bytes:
    """JSON pour un `.json` (indentation 2, UTF-8, saut de ligne final), YAML sinon, dans
    l'ordre des clés lues."""
    if Path(chemin).suffix.lower() == ".json":
        texte = json.dumps(objet, ensure_ascii=False, indent=2, default=_iso) + "\n"
        return texte.encode("utf-8")
    texte = yaml.safe_dump(objet, allow_unicode=True, sort_keys=False)
    return texte.encode("utf-8")


def _squelette(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    generateurs = squelette.lire_generateurs(args.generateur or [])
    sq, resume = squelette.former(generateurs)
    sha = _ecrire(args.sortie, "--sortie", _octets_fiche(sq, args.sortie), reglages)
    return 0, {"squelette": args.sortie, "sha256": sha, "generateurs": resume}


def _relier(args: argparse.Namespace, reglages: dict) -> tuple[int, Any]:
    cible = os.path.realpath(args.sortie)
    for option, chemin in (("--fiche", args.fiche), ("--squelette", args.squelette)):
        if cible == os.path.realpath(chemin):
            raise ErreurUsage(f"--sortie : {args.sortie} est {option} ; un chemin neuf")
    fiche = lire_table(args.fiche, "--fiche")
    sq = lire_table(args.squelette, "--squelette")
    reliee, remplaces, corriges = squelette.relier(fiche, sq)
    sha = _ecrire(args.sortie, "--sortie", _octets_fiche(reliee, args.sortie), reglages)
    rendu = {"fiche": args.sortie, "sha256": sha, "remplaces": remplaces}
    return 0, {**rendu, "corriges": corriges}


# ---------------------------------------------------------------- l'analyseur


def _action(sous: Any, nom: str, aide: str, action: Action) -> argparse.ArgumentParser:
    p = sous.add_parser(nom, help=aide, description=f"{aide} (docs/cartes.md).")
    p.add_argument("--config", help=CONFIG)
    p.set_defaults(func=lambda args: _mener(action, args))
    return p


def register(subparsers: Any) -> None:
    racine = subparsers.add_parser(
        "cartes",
        help="lire les cartes closes, former les corps des cartes (docs/cartes.md)",
        description=(
            "Lire une copie de base ou un fichier show (hermes kanban show <id> --json), "
            "former le corps d'une carte, juger la porte P3 d'une fiche, relier une fiche de "
            "décision aux sorties de ses générateurs. Rien n'est lancé. "
            "Codes : 0 accepté, 1 refusé, 2 erreur d'usage ; p3 : 0 ouverte, 1 fermée, "
            "3 non jugée sous D2."
        ),
    )
    sous = racine.add_subparsers(dest="action", required=True)

    p = _action(
        sous,
        "verdicts-banc",
        "les verdicts des cartes closes du banc d'une version, au format de banc rejouer --verdicts",
        _verdicts_banc,
    )
    p.add_argument(
        "--db", required=True, help="une copie de la kanban.db, hors de chemins.hermes"
    )
    p.add_argument(
        "--version", required=True, help="le dossier de la version de doctrine"
    )
    p.add_argument(
        "--sortie", required=True, help="le fichier des verdicts, chemin neuf"
    )

    p = _action(
        sous,
        "aveugle-corps",
        "le corps de la carte de la sélection à l'aveugle (R30) et sa correspondance",
        _aveugle_corps,
    )
    p.add_argument("--demande", required=True, help="le fichier de la demande")
    p.add_argument(
        "--version",
        action="append",
        required=True,
        help="un fichier de version (deux fois)",
    )
    p.add_argument("--source", action="append", default=[], help="un fichier de source")
    p.add_argument("--graine", required=True, help="la graine du tirage des étiquettes")
    p.add_argument(
        "--corps", required=True, help="le fichier du corps, pour --body-file"
    )
    p.add_argument("--correspondance", required=True, help="le fichier des étiquettes")

    p = _action(
        sous,
        "aveugle-departage",
        "le départage de la sélection à l'aveugle (R30) sur une carte close",
        _aveugle_departage,
    )
    p.add_argument(
        "--show", required=True, help="la sortie de hermes kanban show <id> --json"
    )
    p.add_argument("--correspondance", required=True, help="le fichier des étiquettes")

    p = _action(
        sous,
        "plaidoyer-corps",
        "le corps de la carte du plaidoyer contraire (R70)",
        _plaidoyer_corps,
    )
    p.add_argument("--fiche", required=True, help="la fiche de décision, YAML ou JSON")
    p.add_argument(
        "--corps", required=True, help="le fichier du corps, pour --body-file"
    )

    p = _action(
        sous,
        "continuation",
        "la décision de continuer, jugée sur la signature relue (R69)",
        _continuation,
    )
    p.add_argument("--fiche", required=True, help="la fiche suivie, JSON ou YAML")
    p.add_argument(
        "--p3", required=True, help="le relevé de la P3, JSON {empreinte, heure}"
    )
    p.add_argument(
        "--show", required=True, help="la sortie de hermes kanban show <id> --json"
    )

    p = _action(
        sous,
        "historique-revues",
        "le verdict d'une carte de revue close, au format de echantillonner --verdict (R68)",
        _historique_revues,
    )
    p.add_argument(
        "--db", required=True, help="une copie de la kanban.db, hors de chemins.hermes"
    )
    p.add_argument("--sortie", required=True, help="le fichier du verdict, chemin neuf")
    p.add_argument(
        "--revue", help="la clé revue-<id> à rendre, s'il y a plusieurs revues closes"
    )

    p = _action(
        sous,
        "p3",
        "la porte P3 d'une fiche de décision, par decision.juger_p3 : 0 ouverte, 1 fermée, "
        "3 non jugée sous D2",
        _p3,
    )
    p.add_argument(
        "--fiche", required=True, help="la fiche de décision, JSON (.json) ou YAML"
    )
    p.add_argument(
        "--maintenant",
        help="l'heure du jugement, ISO 8601 à fuseau (2026-11-12T10:00:00Z) ; "
        "sans elle, l'heure courante en UTC",
    )

    p = _action(
        sous,
        "squelette",
        "le squelette d'une fiche de décision, tiré des sorties brutes de ses générateurs et "
        "de leurs rapports : generateurs, passes et options reliés (C9)",
        _squelette,
    )
    p.add_argument(
        "--generateur",
        nargs=3,
        action="append",
        required=True,
        metavar=("NOM", "SORTIE", "RAPPORT"),
        help="un générateur, une fois chacun : son nom, sa sortie brute (hermes -z), son "
        "rapport --usage-file",
    )
    p.add_argument(
        "--sortie", required=True, help="le fichier du squelette, YAML, chemin neuf"
    )

    p = _action(
        sous,
        "relier",
        "la fiche reliée : le lien du squelette posé sur la fiche de la proposante, chaque "
        "finaliste rendu au générateur de son option (C9)",
        _relier,
    )
    p.add_argument(
        "--fiche", required=True, help="la fiche de la proposante, JSON (.json) ou YAML"
    )
    p.add_argument(
        "--squelette", required=True, help="le squelette de empire cartes squelette"
    )
    p.add_argument(
        "--sortie",
        required=True,
        help="la fiche reliée, JSON pour un .json, YAML sinon, chemin neuf",
    )
