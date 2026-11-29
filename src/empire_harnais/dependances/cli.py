"""`empire dependances <action>` : verifier, catalogue, essayer (docs/INTERFACES.md, § 3).

Codes de sortie : 0 accepté, 1 refusé, 2 erreur d'usage ou lecture impossible. Une ligne par
manque ; `--json` rend la même chose en JSON. Les réglages viennent de la section
`dependances` d'empire.yaml (lus par `config.valeur`) ; les arguments les complètent ou les
remplacent. Rien n'est écrit sous la racine de Hermes (`chemins.hermes`, ou `--hermes`).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml

from empire_harnais import config
from empire_harnais.dependances import catalogue, essai, lecture, verifier

ACCEPTE, REFUSE, USAGE = 0, 1, 2
SECTION = "dependances"


class _Usage(ValueError):
    """Un argument mal formé."""


def _erreur(message: str) -> int:
    print(message, file=sys.stderr)
    return USAGE


def _reglages(args: argparse.Namespace) -> dict[str, Any] | None:
    """Les réglages injectés (tests, appelants), ou ceux du chargeur du harnais."""
    deja = getattr(args, "reglages", None)
    if deja is not None:
        return deja
    try:
        return config.charger(args.config)
    except (OSError, ValueError) as exc:
        print(f"réglages illisibles : {exc}", file=sys.stderr)
        return None


def _v(reglages: dict[str, Any], cle: str) -> Any:
    return config.valeur(reglages, f"{SECTION}.{cle}")


def _hermes(args: argparse.Namespace, reglages: dict[str, Any]) -> Path:
    if args.hermes:
        return Path(args.hermes).expanduser()
    return config.chemin_reglage(reglages, "chemins.hermes")


def _chemin(valeur: Any) -> Path | None:
    return Path(str(valeur)).expanduser() if valeur else None


def _sous(chemin: Path, racine: Path) -> bool:
    return chemin.resolve().is_relative_to(racine.resolve())


def _paires(valeurs: list[str], option: str) -> dict[str, str]:
    paires = {}
    for valeur in valeurs:
        cle, _, val = valeur.partition("=")
        if not cle or not val:
            raise _Usage(f"{option} attend CLE=VALEUR, reçu {valeur!r}")
        paires[cle] = val
    return paires


# ---------------------------------------------------------------- verifier


def _options(args: argparse.Namespace, reglages: dict[str, Any]) -> verifier.Options:
    sources = {**_v(reglages, "sources"), **_paires(args.sources, "--sources")}
    fournisseurs = {
        **_v(reglages, "fournisseurs"),
        **_paires(args.fournisseur, "--fournisseur"),
    }
    plugins = args.plugin if args.plugin is not None else _v(reglages, "plugins")
    return verifier.Options(
        plugins=tuple(plugins),
        sources={k: Path(str(p)).expanduser() for k, p in sources.items()},
        fournisseurs=fournisseurs,
    )


def cmd_verifier(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        options = _options(args, reglages)
    except _Usage as exc:
        return _erreur(f"usage : {exc}")
    try:
        manques = verifier.verifier(_hermes(args, reglages), options)
    except (OSError, ValueError, yaml.YAMLError) as exc:
        return _erreur(f"lecture impossible : {exc}")
    if args.json:
        print(json.dumps([asdict(m) for m in manques], ensure_ascii=False, indent=2))
    else:
        print("\n".join(verifier.en_lignes(manques)))
    strict = args.strict or bool(_v(reglages, "strict"))
    return REFUSE if verifier.refuse(manques, strict) else ACCEPTE


# ---------------------------------------------------------------- catalogue


def cmd_catalogue(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    hermes = _hermes(args, reglages)
    copies = _chemin(args.copies or _v(reglages, "catalogue.copies"))
    correctifs = _chemin(args.correctifs or _v(reglages, "catalogue.correctifs"))
    for chemin, nom in ((copies, "des copies"), (correctifs, "des correctifs")):
        refus = catalogue.refus_de_dossier(chemin, hermes, nom) if chemin else None
        if refus:
            return _erreur(refus)
    copies = copies or Path(tempfile.mkdtemp(prefix="empire-catalogue-", dir="/tmp"))
    try:
        releves = catalogue.relever(
            hermes, copies, correctifs, int(_v(reglages, "catalogue.delai_git_s"))
        )
    except catalogue.Refus as exc:
        return _erreur(str(exc))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return _erreur(f"relevé impossible : {exc}")
    if args.json:
        print(json.dumps(releves, ensure_ascii=False, indent=2))
    else:
        print("\n".join(catalogue.en_texte(r) for r in releves))
    return REFUSE if any(catalogue.a_preserver(r) for r in releves) else ACCEPTE


# ---------------------------------------------------------------- essayer


def _refus_essai(sortie: Path, cache: Path | None, hermes: Path) -> str | None:
    """Les refus du script d'essai, rendus avant de lancer quoi que ce soit."""
    for chemin in (sortie, cache):
        if chemin is not None and _sous(chemin, hermes):
            return f"refusé : {chemin} est sous {hermes}"
    if sortie.exists() and any(sortie.iterdir()):
        return f"le dossier de sortie doit être neuf : {sortie}"
    return None


def _interpreteur(args, reglages, hermes: Path) -> Path:
    choisi = _chemin(args.python or _v(reglages, "essai.python"))
    python = choisi or lecture.python_passerelle(hermes)
    if not python.is_file():
        raise ValueError(f"{python} n'existe pas")
    return python


def cmd_essayer(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    hermes = _hermes(args, reglages)
    sortie = Path(args.sortie).expanduser()
    cache = _chemin(args.cache or _v(reglages, "essai.cache"))
    refus = _refus_essai(sortie, cache, hermes)
    if refus:
        return _erreur(refus)
    try:
        python = _interpreteur(args, reglages, hermes)
    except (OSError, ValueError) as exc:
        return _erreur(f"interpréteur de la passerelle introuvable : {exc}")
    delai = int(_v(reglages, "essai.delai_uv_s"))
    commande = [str(python), "-I", "-B", str(Path(essai.__file__)), "--hermes", str(hermes),
                *(a for c in args.candidat for a in ("--candidat", c)),
                "--sortie", str(sortie), "--delai", str(delai),
                *(["--cache", str(cache)] if cache else [])]  # fmt: skip
    fini = subprocess.run(
        commande, capture_output=True, text=True, timeout=delai + 300, check=False
    )
    sys.stdout.write(fini.stdout)
    sys.stderr.write(fini.stderr)
    return fini.returncode


# ---------------------------------------------------------------- enregistrement


def _communs(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--config", default=None, help="fichier empire.yaml")
    parser.add_argument(
        "--hermes", default=None, help="racine de Hermes (défaut : chemins.hermes)"
    )


def _parser_verifier(actions) -> None:
    p = actions.add_parser(
        "verifier",
        help="dépendances des plugins déclarées par la voie native (lecture seule)",
    )
    _communs(p)
    p.add_argument(
        "--plugin",
        action="append",
        default=None,
        help="limiter à ce plugin (répétable)",
    )
    p.add_argument(
        "--sources",
        action="append",
        default=[],
        metavar="NOM=CHEMIN",
        help="racine du code qu'un plugin cale met sur sys.path (répétable)",
    )
    p.add_argument(
        "--fournisseur",
        action="append",
        default=[],
        metavar="FOYER=NOM",
        help="memory.provider attendu ; FOYER vaut racine ou un nom de profil",
    )
    p.add_argument("--strict", action="store_true", help="une alerte suffit à refuser")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_verifier)  # fmt: skip


def _parser_catalogue(actions) -> None:
    p = actions.add_parser(
        "catalogue",
        help="modifications locales des plugins installés depuis un dépôt, sur copie",
    )
    _communs(p)
    p.add_argument(
        "--copies", default=None, help="dossier neuf, hors de la racine de Hermes"
    )
    p.add_argument("--correctifs", default=None, help="où écrire un .diff par plugin")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_catalogue)  # fmt: skip


def _parser_essayer(actions) -> None:
    p = actions.add_parser(
        "essayer", help="résolution à blanc de PM avec des manifestes candidats"
    )
    _communs(p)
    p.add_argument(
        "--candidat", action="append", default=[], metavar="IDENTITE=DOSSIER"
    )
    p.add_argument(
        "--sortie", required=True, help="dossier neuf, hors de la racine de Hermes"
    )
    p.add_argument(
        "--cache", default=None, help="cache uv réutilisable, hors de Hermes"
    )
    p.add_argument(
        "--python",
        default=None,
        help="interpréteur de la passerelle (défaut : facts.json)",
    )
    p.set_defaults(func=cmd_essayer)  # fmt: skip


def register(sub) -> None:
    parser = sub.add_parser(
        "dependances", help="dépendances des plugins de Hermes (B6)"
    )
    actions = parser.add_subparsers(dest="action", required=True)
    _parser_verifier(actions)
    _parser_catalogue(actions)
    _parser_essayer(actions)
