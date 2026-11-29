"""`empire patron controle-etape | controle-carte | generer-skill` (INTERFACES § 3).

Sortie courte, faite pour un agent : une ligne de verdict, un manque par ligne, au plus
`patron.sortie_lignes_max` lignes, puis un pointeur vers le journal où tout est écrit.
Codes : 0 accepté, 1 refusé, 2 erreur d'usage.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

from . import contrats, controle_carte, controle_etape, skill
from .documents import ErreurDocument
from ..config import charger
from .reglages import lire


def register(sub: argparse._SubParsersAction) -> None:
    p = sub.add_parser("patron", help="le patron : contrôles de forme et skill")
    actions = p.add_subparsers(dest="action", required=True)
    e = actions.add_parser(
        "controle-etape", help="contrôle la forme d'une sortie d'étape"
    )
    e.add_argument("fichier", help="la sortie : Markdown à frontmatter YAML, ou YAML")
    e.add_argument(
        "--etape", type=int, help="l'étape imposée (sinon celle du frontmatter)"
    )
    _communs(e)
    e.set_defaults(func=_controle_etape)
    c = actions.add_parser(
        "controle-carte", help="contrôle de complétude de la carte du brouillard"
    )
    c.add_argument("fichier", help="la carte du brouillard")
    c.add_argument(
        "--facettes",
        default="",
        help="facettes imposées en plus, séparées par des virgules",
    )
    _communs(c)
    c.set_defaults(func=_controle_carte)
    g = actions.add_parser(
        "generer-skill", help="génère le skill patron depuis contrats.yaml"
    )
    g.add_argument("dossier", help="le dossier du skill, par exemple skills/patron")
    g.add_argument(
        "--verifier", action="store_true", help="compare sans écrire (0 si identique)"
    )
    g.add_argument("--json", action="store_true", help="rend le résultat en JSON")
    g.add_argument(
        "--config", help="le fichier empire.yaml (sinon le chemin par défaut)"
    )
    g.set_defaults(func=_generer_skill)


def _communs(p: argparse.ArgumentParser) -> None:
    p.add_argument("--json", action="store_true", help="rend le résultat en JSON")
    p.add_argument("--journal", help="le journal du détail (sinon patron.journal)")
    p.add_argument(
        "--config", help="le fichier empire.yaml (sinon le chemin par défaut)"
    )


def _erreur(message: str) -> int:
    print(f"erreur : {message}", file=sys.stderr)
    return 2


def _reglages(args: argparse.Namespace) -> dict[str, Any]:
    try:
        return charger(args.config)
    except (
        Exception
    ) as e:  # frontière : toute erreur de chargement est une erreur d'usage
        raise ErreurDocument(f"réglages illisibles : {e}") from e


def _incoherente(args: argparse.Namespace, reglages: dict[str, Any]) -> int | None:
    """Les réglages de l'instance contre les contrats, avant tout (A6-9) : une incohérence rend 2,
    chaque clé en cause nommée, sans rien écrire ni juger ; None si tout tient."""
    if not contrats.incoherences(reglages):
        return None
    trouvees = contrats.incoherences_par_cle(reglages)  # les mêmes, avec leur clé
    cles = (
        ", ".join(dict.fromkeys(c for c, _ in trouvees if c)) or "aucune, les contrats"
    )
    instance = args.config or "l'instance par défaut"
    lignes = [
        f"erreur : réglages incohérents avec les contrats du patron ({instance}), "
        f"clés en cause : {cles}"
    ]
    lignes += [
        f"- {c} : {t}" if c and not t.startswith(c) else f"- {t}" for c, t in trouvees
    ]
    print("\n".join(lignes), file=sys.stderr)
    return 2


def _journaliser(args, reglages, entree: dict[str, Any]) -> str:
    chemin = Path(args.journal or lire(reglages, "patron.journal")).expanduser()
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with open(chemin, "a", encoding="utf-8") as f:
            f.write(
                json.dumps(
                    {
                        "ts": dt.datetime.now()
                        .astimezone()
                        .isoformat(timespec="seconds"),
                        **entree,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    except OSError as e:
        print(f"journal non écrit : {chemin} ({e})", file=sys.stderr)
    return str(chemin)


def _imprimer(
    args, reglages, verdict: str, manques: list[str], journal: str, extra: dict
) -> int:
    if args.json:
        print(
            json.dumps(
                {
                    "accepte": not manques,
                    "manques": manques,
                    "journal": journal,
                    **extra,
                },
                ensure_ascii=False,
            )
        )
        return 1 if manques else 0
    if not manques:
        print(f"accepté : {verdict}")
        return 0
    mot = "manque" if len(manques) == 1 else "manques"
    lignes = [f"refusé : {verdict}, {len(manques)} {mot}"]
    maximum = max(int(lire(reglages, "patron.sortie_lignes_max") or 10), 2)
    if len(manques) <= maximum - 1:
        lignes += [f"- {m}" for m in manques]
    else:
        montres = manques[: maximum - 2]
        lignes += [f"- {m}" for m in montres]
        lignes.append(
            f"… et {len(manques) - len(montres)} autres, détail dans {journal}"
        )
    print("\n".join(lignes))
    return 1


def _controle_etape(args: argparse.Namespace) -> int:
    try:
        reglages = _reglages(args)
    except ErreurDocument as e:
        return _erreur(str(e))
    incoherente = _incoherente(args, reglages)
    if incoherente is not None:
        return incoherente
    try:
        r = controle_etape.controler_fichier(args.fichier, reglages, etape=args.etape)
    except ErreurDocument as e:
        return _erreur(str(e))
    extra = {
        "fichier": r.fichier,
        "etape": r.etape,
        "nom": r.nom,
        "outils_exiges": r.outils_exiges,
    }
    journal = _journaliser(
        args,
        reglages,
        {
            "commande": "controle-etape",
            "accepte": not r.manques,
            "manques": r.manques,
            **extra,
        },
    )
    return _imprimer(
        args,
        reglages,
        f"{r.fichier} (étape {r.etape}, {r.nom})",
        r.manques,
        journal,
        extra,
    )


def _controle_carte(args: argparse.Namespace) -> int:
    facettes = [f.strip() for f in args.facettes.split(",") if f.strip()]
    try:
        reglages = _reglages(args)
        manques = controle_carte.controler_fichier(args.fichier, reglages, facettes)
    except ErreurDocument as e:
        return _erreur(str(e))
    fichier = str(Path(args.fichier).expanduser())
    journal = _journaliser(
        args,
        reglages,
        {
            "commande": "controle-carte",
            "fichier": fichier,
            "accepte": not manques,
            "manques": manques,
        },
    )
    return _imprimer(
        args,
        reglages,
        f"{fichier} (carte du brouillard)",
        manques,
        journal,
        {"fichier": fichier},
    )


def _generer_skill(args: argparse.Namespace) -> int:
    try:
        reglages = _reglages(args)
    except ErreurDocument as e:
        return _erreur(str(e))
    incoherente = _incoherente(args, reglages)
    if incoherente is not None:
        return incoherente
    try:
        hermes = lire(reglages, "chemins.hermes") or "~/.hermes"
        if args.verifier:
            return _verifier_skill(args)
        fichiers = skill.ecrire(args.dossier, hermes=hermes)
    except (ErreurDocument, skill.ErreurSkill) as e:
        return _erreur(str(e))
    empreinte = skill.empreinte(fichiers)
    if args.json:
        print(
            json.dumps(
                {
                    "dossier": args.dossier,
                    "fichiers": len(fichiers),
                    "empreinte": empreinte,
                }
            )
        )
    else:
        print(
            f"skill écrit : {args.dossier} ({len(fichiers)} fichiers, empreinte {empreinte[:16]})"
        )
    return 0


def _verifier_skill(args: argparse.Namespace) -> int:
    ecarts = skill.comparer(args.dossier)
    empreinte = skill.empreinte(skill.rendre())
    if args.json:
        print(
            json.dumps(
                {
                    "dossier": args.dossier,
                    "identique": not ecarts,
                    "ecarts": ecarts,
                    "empreinte": empreinte,
                },
                ensure_ascii=False,
            )
        )
    elif not ecarts:
        print(f"identique : {args.dossier} (empreinte {empreinte[:16]})")
    else:
        mot = "écart" if len(ecarts) == 1 else "écarts"
        print(
            "\n".join(
                [f"différent : {args.dossier}, {len(ecarts)} {mot}"]
                + [f"- {e}" for e in ecarts]
            )
        )
    return 1 if ecarts else 0
