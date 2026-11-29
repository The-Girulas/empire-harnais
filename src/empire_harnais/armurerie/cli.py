"""`empire armurerie <action>` (J3, C3 ; docs/armurerie.md) : recenser, ecarts, controle-ajouts,
audit.

Codes (docs/INTERFACES.md, § 3) : 0 accepté, 1 refusé, 2 erreur d'usage. `recenser` rend 1 quand
une source est illisible : le catalogue est écrit, chaque source illisible nommée sur l'erreur et
sous `anomalies`. Un `--config` nommé qui n'existe pas rend 2 (docs/INTERFACES.md:49). Avec
`--json`, la sortie standard porte un seul document JSON. Sortie et erreur passent le masque de
`secrets.motifs`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config

from . import ajouts, catalogue, ecarts
from .commun import ErreurUsage, abreger, masquer, motifs, onglet_demande, regle

Resultat = tuple[int, Any, list[str]]
Action = Callable[[argparse.Namespace, dict[str, Any]], Resultat]
AIDE_CONFIG = (
    "empire.yaml ; sans lui, l'ordre de config.charger "
    "($EMPIRE_CONFIG, ./empire.yaml, ~/.config/empire/empire.yaml)"
)


def _emettre(
    lignes: list[str], compiles: list[re.Pattern[str]], erreur: bool = False
) -> None:
    flux = sys.stderr if erreur else sys.stdout
    for ligne in lignes:
        print(masquer(ligne, compiles), file=flux)


def _mener(action: Action, args: argparse.Namespace) -> int:
    """Charge les réglages, lance l'action, rend son code ; toute erreur d'usage rend 2."""
    compiles = motifs({})
    try:
        reglages = config.charger(args.config)
        compiles = motifs(reglages)
        code, document, lignes = action(args, reglages)
    except (ErreurUsage, OSError, ValueError, yaml.YAMLError) as e:
        _emettre([f"armurerie : {e}"], compiles, erreur=True)
        return 2
    if args.json:
        _emettre(
            [json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True)],
            compiles,
        )
    else:
        _emettre(lignes, compiles)
    return code


# ---------------------------------------------------------------- les quatre actions


def _recenser(args: argparse.Namespace, reglages: dict[str, Any]) -> Resultat:
    sortie = Path(args.sortie).expanduser()
    catalogue.verifier_sortie(sortie, reglages)
    avec_onglet = onglet_demande(reglages)
    cat = catalogue.recenser(reglages, args.modeles)
    ecrits, avis = catalogue.ecrire(cat, sortie, reglages, avec_onglet)
    for ligne in [*cat["anomalies"], *avis]:
        _emettre([f"armurerie : {ligne}"], motifs(reglages), erreur=True)
    resume = ", ".join(
        f"{t} {sum(n.values())}" for t, n in sorted(cat["resume"].items())
    )
    document = {
        "catalogue": str(ecrits[0]),
        "onglet": str(sortie / catalogue.NOM_ONGLET) if avec_onglet else None,
        "armes": len(cat["armes"]),
        "profils": cat["profils"],
        "resume": cat["resume"],
        "anomalies": cat["anomalies"],
    }
    lignes = [
        f"catalogue : {abreger(ecrits[0])} ({len(cat['armes'])} armes ; {resume})",
        f"profils : {', '.join(cat['profils'])}",
    ]
    if avec_onglet:
        lignes.append(f"onglet : {abreger(sortie / catalogue.NOM_ONGLET)}")
    return (1 if cat["anomalies"] else 0), document, lignes


def _ecarts(args: argparse.Namespace, reglages: dict[str, Any]) -> Resultat:
    cat = ecarts.lire_catalogue(Path(args.catalogue).expanduser(), "--catalogue")
    base = ecarts.lire_base(Path(args.base).expanduser())
    fichier = Path(args.explications).expanduser() if args.explications else None
    document = ecarts.rapport(base, cat, ecarts.lire_explications(fichier))
    code = 0 if document["non_expliques"] == 0 else 1
    return code, document, ecarts.lignes_texte(document)


def _controle(args: argparse.Namespace, reglages: dict[str, Any]) -> Resultat:
    document = ajouts.controle(Path(args.registre).expanduser(), regle(reglages))
    lignes = ajouts.lignes_manques(document["manques"])
    lignes.append(f"{document['entrees']} entrées, {len(document['manques'])} manques")
    return (0 if not document["manques"] else 1), document, lignes


def _audit(args: argparse.Namespace, reglages: dict[str, Any]) -> Resultat:
    etapes = regle(reglages)
    avant = ecarts.lire_catalogue(Path(args.avant).expanduser(), "--avant")
    apres = ecarts.lire_catalogue(Path(args.apres).expanduser(), "--apres")
    document = ajouts.audit(avant, apres, Path(args.registre).expanduser(), etapes)
    return (
        (0 if not document["non_traces"] else 1),
        document,
        ajouts.lignes_audit(document),
    )


# ---------------------------------------------------------------- l'analyseur


def _action(
    actions: argparse._SubParsersAction, nom: str, aide: str, fonction: Action
) -> argparse.ArgumentParser:
    p = actions.add_parser(nom, help=aide, description=aide)
    p.add_argument("--config", help=AIDE_CONFIG)
    p.add_argument(
        "--json", action="store_true", help="un seul document JSON sur la sortie"
    )
    p.set_defaults(func=lambda args: _mener(fonction, args))
    return p


def register(subparsers: argparse._SubParsersAction) -> None:
    p = subparsers.add_parser(
        "armurerie",
        help="le catalogue des armes de l'Empire, l'écart avec J0, les ajouts (docs/armurerie.md)",
        description="L'Armurerie (R43, R44) : recenser, ecarts, controle-ajouts, audit.",
    )
    actions = p.add_subparsers(dest="action", required=True)

    r = _action(actions, "recenser",
                "écrit <sortie>/catalogue.json et, si extensions.armurerie.onglet, "
                "<sortie>/onglet/", _recenser)  # fmt: skip
    r.add_argument(
        "--sortie", required=True, help="le dossier où écrire, hors de chemins.hermes"
    )
    r.add_argument(
        "--modeles", help="une déclaration des modèles locaux, à la place du module"
    )

    e = _action(actions, "ecarts", "compare un catalogue à l'inventaire de J0", _ecarts)
    e.add_argument("--catalogue", required=True, help="un catalogue.json")
    e.add_argument("--base", required=True, help="[source privée] de J0")
    e.add_argument("--explications", help="explications: [{type, profil, cle, raison}]")

    c = _action(
        actions,
        "controle-ajouts",
        "juge chaque entrée du registre des ajouts",
        _controle,
    )
    c.add_argument(
        "--registre", required=True, help="le registre des ajouts (Markdown)"
    )

    a = _action(
        actions,
        "audit",
        "juge que chaque ajout entre deux catalogues est tracé",
        _audit,
    )
    a.add_argument("--avant", required=True, help="le catalogue d'avant")
    a.add_argument("--apres", required=True, help="le catalogue d'après")
    a.add_argument(
        "--registre", required=True, help="le registre des ajouts (Markdown)"
    )
