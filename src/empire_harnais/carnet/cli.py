"""`empire carnet controler | reprise | lire | ecrire | gabarit | fumee | rappel | recette`.

Codes : 0 accepté, 1 refusé, 2 erreur d'usage (fichier illisible, JSON invalide). Une raison
par ligne sur la sortie ; jamais de trace Python.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config

from . import recette
from .ancre import CarnetRefuse, ecrire, lire
from .compaction import rappel
from .forme import controler
from .fumee import fumer
from .gabarit import texte
from .rendu import rendre


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser(
        "carnet", help="le carnet de marche : contrôle, reprise, écriture ancrée"
    )
    actions = p.add_subparsers(dest="action", required=True)
    c = actions.add_parser("controler", help="refuse un carnet hors de la forme")
    c.add_argument("fichier")
    c.add_argument(
        "--base", help="le dossier des preuves relatives (sinon celui du fichier)"
    )
    _communs(c, _controler)
    r = actions.add_parser(
        "reprise", help="imprime la fiche de reprise d'un carnet accepté"
    )
    r.add_argument("fichier")
    _communs(r, _reprise)
    ly = actions.add_parser("lire", help="rend l'empreinte puis le JSON")
    ly.add_argument("fichier")
    _communs(ly, _lire)
    e = actions.add_parser(
        "ecrire", help="écriture ancrée : refusée si la version a changé"
    )
    e.add_argument("fichier")
    e.add_argument("--depuis", required=True, help="le fichier JSON du nouveau carnet")
    e.add_argument("--empreinte", required=True, help="l'empreinte lue, ou « neuf »")
    _communs(e, _ecrire)
    g = actions.add_parser("gabarit", help="imprime le gabarit du carnet")
    g.set_defaults(func=_garde(_gabarit))
    f = actions.add_parser("fumee", help="le test de fumée de la prise de poste")
    f.add_argument("fichier")
    f.add_argument(
        "--base", help="le dossier des chemins relatifs (sinon celui du fichier)"
    )
    _communs(f, _fumee)
    ra = actions.add_parser("rappel", help="le rappel à relire après une compaction")
    ra.add_argument("fichier")
    _communs(ra, _rappel)
    _recette(actions)


def _communs(p: argparse.ArgumentParser, func) -> None:
    p.add_argument("--config", help="le fichier empire.yaml")
    p.set_defaults(func=_garde(func))


def _garde(func):
    """Une erreur d'usage donne le code 2 ; un carnet refusé, le code 1 et ses raisons."""

    def appel(args: argparse.Namespace) -> int:
        try:
            return func(args)
        except CarnetRefuse as e:
            print("\n".join(e.raisons))
            return 1
        except (OSError, ValueError, UnicodeDecodeError) as e:
            print(f"erreur : {e}", file=sys.stderr)
            return 2

    return appel


def _reglages(args: argparse.Namespace) -> dict[str, Any] | None:
    return config.charger(args.config) if args.config else None


def _carnet(args: argparse.Namespace) -> dict[str, Any]:
    return lire(args.fichier)[0]


def _controler(args: argparse.Namespace) -> int:
    base = Path(args.base) if args.base else Path(args.fichier).parent
    raisons = controler(_carnet(args), base=base, reglages=_reglages(args))
    print("\n".join(raisons))
    return 1 if raisons else 0


def _reprise(args: argparse.Namespace) -> int:
    carnet, reglages = _carnet(args), _reglages(args)
    raisons = controler(carnet, base=Path(args.fichier).parent, reglages=reglages)
    if raisons:
        print("\n".join(raisons))
        return 1
    print(rendre(carnet, reglages=reglages))
    return 0


def _lire(args: argparse.Namespace) -> int:
    carnet, empreinte = lire(args.fichier)
    print(f"empreinte: {empreinte}")
    print(json.dumps(carnet, ensure_ascii=False, indent=2))
    return 0


def _ecrire(args: argparse.Namespace) -> int:
    reglages = config.charger(args.config)
    nouveau = json.loads(Path(args.depuis).read_text(encoding="utf-8"))
    lue = None if args.empreinte == "neuf" else args.empreinte
    print(f"empreinte: {ecrire(args.fichier, nouveau, lue, reglages=reglages)}")
    return 0


def _gabarit(args: argparse.Namespace) -> int:
    print(texte(), end="")
    return 0


def _lire_carnet(fichier: str) -> dict[str, Any]:
    """Le carnet du fichier ; un JSON illisible est une erreur d'usage (code 2)."""
    try:
        return lire(fichier)[0]
    except CarnetRefuse as e:
        raise ValueError("; ".join(e.raisons)) from e


def _fumee(args: argparse.Namespace) -> int:
    carnet = _lire_carnet(args.fichier)
    base = Path(args.base) if args.base else Path(args.fichier).parent
    rendu = fumer(carnet, base=base, reglages=_reglages(args))
    print("\n".join(rendu.lignes))
    return 0 if rendu.ok else 1


def _rappel(args: argparse.Namespace) -> int:
    carnet = _lire_carnet(args.fichier)
    print(rappel(carnet, chemin=args.fichier, reglages=_reglages(args)))
    return 0


# ---------------------------------------------------------------- recette


def _recette(actions: argparse._SubParsersAction) -> None:
    r = actions.add_parser(
        "recette", help="le registre de recette d'une campagne (JSON)"
    )
    sous = r.add_subparsers(dest="verbe", required=True)
    b = sous.add_parser("bilan", help="le bilan en JSON ; 0 si la fin est tenue")
    b.add_argument("fichier")
    _communs(b, _bilan)
    c = sous.add_parser("controler", help="refuse un registre hors de la forme")
    c.add_argument("fichier")
    c.add_argument("--base", help="le dossier des preuves relatives")
    c.add_argument("--controleur", help="vaut profils.controleur")
    _communs(c, _controler_registre)
    p = sous.add_parser("proposer", help="l'exécutant propose, avec sa preuve")
    p.add_argument("fichier")
    p.add_argument("id")
    p.add_argument("--preuve", required=True, help="la preuve, en JSON")
    p.add_argument("--par", required=True, help="le profil qui propose")
    p.add_argument("--base", help="le dossier des preuves relatives")
    _communs(p, _proposer)
    v = sous.add_parser("valider", help="le Contrôleur tient l'élément proposé")
    v.add_argument("fichier")
    v.add_argument("id")
    v.add_argument("--par", required=True, help="le profil qui valide")
    v.add_argument("--controleur", required=True, help="vaut profils.controleur")
    _communs(v, _valider)


def _registre(fichier: str) -> dict[str, Any]:
    try:
        return recette.lire_registre(fichier)
    except CarnetRefuse as e:
        raise ValueError("; ".join(e.raisons)) from e


def _base(args: argparse.Namespace) -> Path:
    return Path(args.base) if args.base else Path(args.fichier).parent


def _avec_controleur(args: argparse.Namespace) -> dict[str, Any]:
    reglages = _reglages(args) or {}
    nom = getattr(args, "controleur", None)
    if nom is None:
        return reglages
    return config.fusionner(reglages, {"profils": {"controleur": nom}})


def _bilan(args: argparse.Namespace) -> int:
    rendu = recette.bilan(_registre(args.fichier))
    print(json.dumps(rendu, ensure_ascii=False, indent=2))
    return 0 if rendu["fini"] else 1


def _controler_registre(args: argparse.Namespace) -> int:
    registre = _registre(args.fichier)
    raisons = recette.controler_registre(
        registre, base=_base(args), reglages=_avec_controleur(args)
    )
    print("\n".join(raisons))
    return 1 if raisons else 0


def _proposer(args: argparse.Namespace) -> int:
    registre = _registre(args.fichier)
    preuve = json.loads(args.preuve)
    neuf = recette.proposer(
        registre, args.id, preuve=preuve, par=args.par, base=_base(args)
    )
    recette.ecrire_registre(args.fichier, neuf)
    return 0


def _valider(args: argparse.Namespace) -> int:
    registre = _registre(args.fichier)
    neuf = recette.valider(
        registre, args.id, par=args.par, reglages=_avec_controleur(args)
    )
    recette.ecrire_registre(args.fichier, neuf)
    return 0
