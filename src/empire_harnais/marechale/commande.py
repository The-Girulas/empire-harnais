"""`python -m empire_harnais.marechale` : rendre, verifier, skills, profil, contraintes
(docs/marechale.md).

Codes : 0 accepté, 1 refusé, 2 erreur d'usage (comme la relève, docs/releve.md, « Codes »).
Un refus écrit chaque motif sur sa propre ligne de la sortie d'erreur.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.marechale import cles, contraintes, instance
from empire_harnais.marechale.rendu import bornes, rendre
from empire_harnais.marechale.soul import motifs_de_refus, mots, noms_de_l_index

ACCEPTE, REFUSE, USAGE = 0, 1, 2


class _Usage(Exception):
    """Une erreur d'usage : un fichier nommé introuvable ou des réglages invalides."""


def _parseur() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m empire_harnais.marechale",
        description="La SOUL de la Maréchale : rendre, verifier, skills, profil, contraintes.",
    )
    sous = p.add_subparsers(dest="commande", required=True)
    r = sous.add_parser(
        "rendre", help="rendre la SOUL depuis le gabarit et empire.yaml"
    )
    r.add_argument("--config", required=True, help="le fichier empire.yaml")
    r.add_argument("--sortie", help="le fichier de la SOUL ; sinon la sortie standard")
    v = sous.add_parser("verifier", help="juger une SOUL sous empire.yaml")
    v.add_argument("--config", required=True, help="le fichier empire.yaml")
    v.add_argument("--soul", required=True, help="le fichier de la SOUL")
    s = sous.add_parser("skills", help="les noms de l'index des skills d'une SOUL")
    s.add_argument("--soul", required=True, help="le fichier de la SOUL")
    d = sous.add_parser("profil", help="rendre les jetons d'un profil (I-3)")
    d.add_argument("--config", required=True, help="le fichier empire.yaml")
    d.add_argument("--general", required=True, help="le général dont l'appel est rendu")
    d.add_argument("--source", required=True, help="le dossier du profil à rendre")
    d.add_argument("--sortie", required=True, help="le dossier rendu (neuf ou vide)")
    c = sous.add_parser("contraintes", help="les Contraintes Dures des SOUL (I-6)")
    c.add_argument("--config", required=True, help="le fichier empire.yaml")
    c.add_argument("--profil", action="append", help="un profil ; sinon tous")
    c.add_argument("--json", action="store_true", help="le rapport entier en JSON")
    return p


def _reglages(chemin: str) -> dict[str, Any]:
    try:
        return config.charger(chemin)
    except FileNotFoundError as e:
        raise _Usage(str(e)) from e
    except config.ReglagesInvalides as e:
        raise _Usage(f"réglages invalides ({chemin}) :\n{e}") from e


def _lire(chemin: str) -> str:
    try:
        return Path(chemin).read_text(encoding="utf-8")
    except OSError as e:
        raise _Usage(f"SOUL illisible : {chemin} ({e.strerror})") from e


def _refus(motifs: tuple[str, ...] | list[str]) -> int:
    for motif in motifs:
        print(motif, file=sys.stderr)
    return REFUSE


def _rendre(args: argparse.Namespace) -> int:
    rendu = rendre(_reglages(args.config))
    if rendu.texte is None:
        return _refus(rendu.motifs)
    if args.sortie is None:
        sys.stdout.write(rendu.texte)
        return ACCEPTE
    try:
        Path(args.sortie).write_text(rendu.texte, encoding="utf-8")
    except OSError as e:
        return _refus([f"sortie : écriture impossible de {args.sortie} ({e.strerror})"])
    return ACCEPTE


def _verifier(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    texte = _lire(args.soul)
    valeurs, manques = cles.lire(reglages, cles.CLES_DE_LA_VERIFICATION)
    if manques:
        return _refus(manques)
    motifs = motifs_de_refus(texte, bornes(valeurs))
    if motifs:
        return _refus(motifs)
    print(f"accepté : {args.soul} ({mots(texte)} mots)")
    return ACCEPTE


def _skills(args: argparse.Namespace) -> int:
    noms = noms_de_l_index(_lire(args.soul))
    if noms is None:
        return _refus(["section : « L'index de mes skills » absente"])
    for nom in noms:
        print(nom)
    return ACCEPTE


def _profil(args: argparse.Namespace) -> int:
    reglages = _reglages(args.config)
    motifs = instance.rendre_profil(args.source, args.sortie, reglages, args.general)
    return _refus(motifs) if motifs else ACCEPTE


def _contraintes(args: argparse.Namespace) -> int:
    rapport = contraintes.verifier_profils(_reglages(args.config), args.profil)
    if args.json:
        print(json.dumps(rapport, ensure_ascii=False, indent=2))
    for entree in rapport["profils"]:
        for motif in entree["ecarts"]:
            print(f"{entree['profil']} : {motif}", file=sys.stderr)
    if not args.json:
        print(
            f"contraintes : {rapport['tenus']} profil(s) tenu(s), "
            f"{rapport['non_tenus']} non tenu(s)"
        )
    return REFUSE if rapport["non_tenus"] else ACCEPTE


def main(argv: list[str] | None = None) -> int:
    """Le point d'entrée ; rend le code du processus."""
    try:
        args = _parseur().parse_args(argv)
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else USAGE
    actions = {
        "rendre": _rendre,
        "verifier": _verifier,
        "skills": _skills,
        "profil": _profil,
        "contraintes": _contraintes,
    }
    try:
        return actions[args.commande](args)
    except _Usage as e:
        print(f"erreur d'usage : {e}", file=sys.stderr)
        return USAGE
