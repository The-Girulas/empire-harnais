"""`empire registre lire | ecrire | verifier | controle-probleme | controle-lecons | gabarit`
(INTERFACES § 3 ; les leçons : docs/lecons.md).

Codes : 0 accepté, 1 refusé, 2 erreur d'usage. Sortie courte, en français, une ligne par
manque ; `--json` rend la même chose en JSON.

L'auteur d'une écriture est le profil Hermes du processus quand il se reconnaît (HERMES_HOME,
puis HERMES_PROFILE_NAME ou HERMES_PROFILE) ; `--auteur` ne peut pas le contredire.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.lecons import verifier_texte

from . import reglages as R
from .ancre import AuteurRefuse, EcritureRefusee, VersionPerimee, ecrire, lire
from .probleme import controler_fichier
from .redacteur import (
    EnteteIllisible,
    extraire_entete,
    profil_courant,
    verifier_chemins,
)

GABARITS = Path(__file__).resolve().parent / "gabarits"


class ErreurUsage(Exception):
    """Une erreur d'usage : code 2."""


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "registre",
        aliases=["registres"],
        help="les registres : écriture ancrée, rédacteur unique, fiches de problème",
    )
    actions = p.add_subparsers(dest="action", required=True)
    _parseur_lire(actions)
    _parseur_ecrire(actions)
    v = actions.add_parser(
        "verifier", help="contrôle l'en-tête et l'unicité des registres"
    )
    v.add_argument("chemins", nargs="+", help="fichiers ou dossiers de registres")
    _communs(v, _verifier)
    c = actions.add_parser(
        "controle-probleme", help="refuse une fiche de problème close hors des règles"
    )
    c.add_argument(
        "fiche", help="une fiche autonome, ou le registre des problèmes entier"
    )
    c.add_argument(
        "--id", dest="ident", help="ne contrôler que cette fiche du registre"
    )
    _communs(c, _controle_probleme)
    lecons = actions.add_parser(
        "controle-lecons",
        help="refuse une leçon sans verdict ou sans preuve, ou au-delà du plafond de sa mission",
    )
    lecons.add_argument("registre", help="le registre des leçons")
    _communs(lecons, _controle_lecons)
    g = actions.add_parser("gabarit", help="affiche un gabarit d'entrée ou de fiche")
    g.add_argument("nom", choices=sorted(f.stem for f in GABARITS.glob("*.md")))
    g.set_defaults(func=_gabarit)


def _parseur_lire(actions) -> None:
    lecture = actions.add_parser("lire", help="rend l'empreinte puis le contenu")
    lecture.add_argument("chemin")
    _communs(lecture, _lire)


def _parseur_ecrire(actions) -> None:
    e = actions.add_parser(
        "ecrire", help="écriture ancrée : refusée si la version a changé"
    )
    e.add_argument("chemin")
    version = e.add_mutually_exclusive_group(required=True)
    version.add_argument("--empreinte", help="l'empreinte de la version lue")
    version.add_argument(
        "--nouveau", action="store_true", help="créer un fichier absent"
    )
    e.add_argument(
        "--auteur", help="le profil qui écrit (sinon le profil Hermes du processus)"
    )
    e.add_argument(
        "--depuis", help="le fichier du nouveau contenu (sinon l'entrée standard)"
    )
    _communs(e, _ecrire)


def _communs(p: argparse.ArgumentParser, func) -> None:
    p.add_argument("--json", action="store_true", help="rend le résultat en JSON")
    p.add_argument(
        "--config", help="le fichier empire.yaml (sinon le chemin par défaut)"
    )
    p.set_defaults(func=_garde(func))


def _garde(func):
    """Toute erreur d'usage (fichier absent, réglages illisibles) donne le code 2."""

    def appel(args: argparse.Namespace) -> int:
        try:
            return func(args)
        except (ErreurUsage, OSError, ValueError, UnicodeDecodeError) as e:
            print(f"erreur : {e}", file=sys.stderr)
            return 2

    return appel


def _reglages(args: argparse.Namespace) -> dict[str, Any]:
    try:
        return R.charger(args.config)
    except Exception as e:  # frontière : un réglage illisible est une erreur d'usage
        raise ErreurUsage(f"réglages illisibles : {e}") from e


def _json(donnees: dict[str, Any]) -> None:
    print(json.dumps(donnees, ensure_ascii=False))


# ---------------------------------------------------------------- lire et écrire


def _lire(args: argparse.Namespace) -> int:
    contenu, e = lire(args.chemin)
    if args.json:
        try:
            entete = extraire_entete(contenu) or {}
        except EnteteIllisible:
            entete = {}
        _json(
            {
                "chemin": str(Path(args.chemin).expanduser()),
                "empreinte": e,
                "registre": entete.get("registre"),
                "redacteur": entete.get("redacteur"),
                "contenu": contenu,
            }
        )
    else:
        sys.stdout.write(f"empreinte: {e}\n{contenu}")
    return 0


def _auteur(args: argparse.Namespace, reglages: dict[str, Any]) -> str:
    """L'auteur : le profil Hermes du processus ; `--auteur` ne peut pas le contredire."""
    racine = Path(
        os.path.expanduser(config.valeur(reglages, "chemins.hermes", "~/.hermes"))
    )
    detecte = profil_courant(os.environ, racine)
    if args.auteur and detecte and args.auteur != detecte:
        raise AuteurRefuse(
            [
                f"auteur : « {args.auteur} » déclaré, mais ce processus est le profil « {detecte} »"
            ]
        )
    auteur = args.auteur or detecte
    if not auteur:
        raise ErreurUsage("auteur introuvable : passer --auteur <profil>")
    return auteur


def _ecrire(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if args.depuis:
        contenu = Path(args.depuis).read_text(encoding="utf-8")
    else:
        contenu = sys.stdin.read()
    try:
        auteur = _auteur(args, reglages)
        resultat = ecrire(
            args.chemin,
            contenu,
            None if args.nouveau else args.empreinte,
            auteur,
            reglages=reglages,
        )
    except EcritureRefusee as refus:
        return _refus_ecriture(args, refus)
    if args.json:
        _json({"accepte": True, "avant": resultat.avant, "empreinte": resultat.apres})
    else:
        print(f"écrit : empreinte {resultat.apres}")
    return 0


def _refus_ecriture(args: argparse.Namespace, refus: EcritureRefusee) -> int:
    actuelle = refus.actuelle if isinstance(refus, VersionPerimee) else None
    if args.json:
        _json(
            {
                "accepte": False,
                "refus": refus.genre,
                "motifs": refus.motifs,
                "actuelle": actuelle,
            }
        )
    else:
        print("refusé")
        for motif in refus.motifs:
            print(f"- {motif}")
    return 1


# ---------------------------------------------------------------- vérifier, contrôler, gabarits


def _verifier(args: argparse.Namespace) -> int:
    for chemin in args.chemins:
        if not Path(chemin).exists():
            raise ErreurUsage(f"introuvable : {chemin}")
    manques = verifier_chemins([Path(c) for c in args.chemins], _reglages(args))
    if args.json:
        _json({"accepte": not manques, "manques": manques})
    elif manques:
        print("refusé")
        for m in manques:
            print(f"- {m}")
    else:
        print("accepté : en-têtes conformes, noms uniques")
    return 1 if manques else 0


def _controle_probleme(args: argparse.Namespace) -> int:
    verdicts = controler_fichier(args.fiche, _reglages(args), args.ident)
    if args.ident and not verdicts:
        raise ErreurUsage(f"aucune fiche « {args.ident} » dans {args.fiche}")
    refuse = any(v.manques for v in verdicts)
    if args.json:
        fiches = [
            {
                "id": v.ident,
                "statut": str(v.statut) if v.statut is not None else None,
                "manques": v.manques,
            }
            for v in verdicts
        ]
        _json({"accepte": not refuse, "fiches": fiches})
        return 1 if refuse else 0
    if not refuse:
        print(f"accepté : {len(verdicts)} fiche(s) conforme(s)")
        return 0
    print("refusé")
    for v in verdicts:
        for m in v.manques:
            print(f"- {v.ident} : {m}")
    return 1


def _controle_lecons(args: argparse.Namespace) -> int:
    """Un registre des leçons : une ligne par manque. Une clé des leçons absente des
    réglages lève `ReglageRefuse` (une ValueError) : code 2, par `_garde`."""
    texte = Path(args.registre).read_text(encoding="utf-8")
    manques = verifier_texte(texte, _reglages(args))
    if args.json:
        _json({"accepte": not manques, "manques": manques})
    elif manques:
        print("refusé")
        for m in manques:
            print(f"- {m}")
    else:
        print("accepté : registre des leçons conforme")
    return 1 if manques else 0


def _gabarit(args: argparse.Namespace) -> int:
    sys.stdout.write((GABARITS / f"{args.nom}.md").read_text(encoding="utf-8"))
    return 0
