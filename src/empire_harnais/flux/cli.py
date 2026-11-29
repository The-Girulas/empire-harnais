"""`empire flux <action>` : ecrire, verifier, kanban (docs/INTERFACES.md, § 3), couts-cron (J2,
A4-9 : le coût des sessions de cron d'une state.db, docs/evaluateur.md).

Codes de sortie : 0 accepté, 1 refusé, 2 erreur d'usage. Une ligne par manque ; `--json`
rend la même chose en JSON.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path
from typing import Any

from empire_harnais import config, evaluateur
from empire_harnais.flux import reglages as rg
from empire_harnais.flux.ecrire import EvenementRefuse, ecrire, valider
from empire_harnais.flux.kanban import synchroniser

ACCEPTE, REFUSE, USAGE = 0, 1, 2


def _reglages(args: argparse.Namespace) -> dict[str, Any] | None:
    """Les réglages déjà chargés par l'appelant (`args.reglages`), sinon empire.yaml."""
    deja = getattr(args, "reglages", None)
    if deja is not None:
        return deja
    try:
        return config.charger(args.config)
    except (OSError, ValueError) as exc:
        print(f"réglages illisibles : {exc}")
        return None


def _sortir(args: argparse.Namespace, donnees: Any, lignes: list[str]) -> None:
    if args.json:
        print(json.dumps(donnees, ensure_ascii=False))
    else:
        for ligne in lignes:
            print(ligne)


def cmd_ecrire(args: argparse.Namespace) -> int:
    try:
        evenement = json.loads(args.evenement)
    except json.JSONDecodeError as exc:
        print(f"--evenement : JSON illisible ({exc.msg})")
        return USAGE
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        chemin = ecrire(evenement, reglages)
    except EvenementRefuse as refus:
        _sortir(args, {"accepte": False, "manques": refus.raisons}, refus.raisons)
        return REFUSE
    _sortir(args, {"accepte": True, "fichier": str(chemin)}, [f"écrit : {chemin}"])
    return ACCEPTE


def _manques_du_fichier(chemin: Path, reglages: dict[str, Any]) -> list[dict[str, Any]]:
    manques = []
    with open(chemin, encoding="utf-8") as f:
        for numero, brute in enumerate(f, start=1):
            try:
                evenement = json.loads(brute)
            except json.JSONDecodeError:
                manques.append(
                    {
                        "fichier": str(chemin),
                        "ligne": numero,
                        "raison": "JSON illisible",
                    }
                )
                continue
            for raison in valider(evenement, reglages):
                manques.append(
                    {"fichier": str(chemin), "ligne": numero, "raison": raison}
                )
    return manques


def cmd_verifier(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    manques: list[dict[str, Any]] = []
    for nom in args.fichiers:
        chemin = Path(nom).expanduser()
        if not chemin.is_file():
            print(f"{chemin} : fichier absent")
            return USAGE
        manques += _manques_du_fichier(chemin, reglages)
    lignes = [f"{m['fichier']}:{m['ligne']} : {m['raison']}" for m in manques] or [
        "flux conforme"
    ]
    _sortir(args, {"accepte": not manques, "manques": manques}, lignes)
    return REFUSE if manques else ACCEPTE


def _ligne_rapport(rapport: Any) -> str:
    ignores = (
        ", ".join(f"{k} {v}" for k, v in sorted(rapport.ignores.items())) or "aucun"
    )
    ligne = f"{rapport.board} : {rapport.ecrits} écrits, ignorés : {ignores}, curseur {rapport.curseur}"
    if rapport.refuses:
        ligne += f", {rapport.refuses} refusés par l'écrivain"
    if rapport.inconnus:
        ligne += f", sortes inconnues : {', '.join(sorted(rapport.inconnus))}"
    if rapport.archive:
        ligne += f", fini dans son archive {rapport.archive}"
    if rapport.anomalie:
        ligne += f", ANOMALIE : {rapport.anomalie}"
    return ligne


def cmd_kanban(args: argparse.Namespace) -> int:
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    rapports = synchroniser(
        reglages, db=args.db, board=args.board, initialiser=args.initialiser
    )
    _sortir(
        args,
        [asdict(r) for r in rapports],
        [_ligne_rapport(r) for r in rapports] or ["aucun board"],
    )
    return REFUSE if any(r.anomalie for r in rapports) else ACCEPTE


def _ligne_session(session: dict[str, Any]) -> str:
    cout = session.get("cout_usd")
    return (
        f"{session['id']} : {session['modele'] or 'modèle inconnu'}, "
        f"entrée {session['input_tokens']}, sortie {session['output_tokens']}, "
        f"cache lu {session['cache_read_tokens']}, cache écrit {session['cache_write_tokens']}, "
        f"coût {'inconnu' if cout is None else f'{cout:.8f} $'}"
    )


def cmd_couts_cron(args: argparse.Namespace) -> int:
    """Les sessions de cron d'une state.db, lue en lecture seule, et leur coût par la table des
    prix (celle du module, ou `--prix`). Une base absente : code 2, et elle n'est pas créée."""
    db = Path(args.db).expanduser()
    if not db.is_file():
        print(f"base absente : {db}")
        return USAGE
    reglages = _reglages(args)
    if reglages is None:
        return USAGE
    try:
        table = evaluateur.charger_table(args.prix)
        sessions = evaluateur.sessions_cron(
            db, table=table, attente_ms=rg.attente_verrou_ms(reglages)
        )
    except (evaluateur.TableIllisible, sqlite3.Error, OSError) as exc:
        print(f"{db} : lecture impossible ({exc})")
        return USAGE
    connus = [s["cout_usd"] for s in sessions if "cout_usd" in s]
    total = float(sum((Decimal(str(c)) for c in connus), Decimal(0)))
    sans_cout = len(sessions) - len(connus)
    lignes = [_ligne_session(s) for s in sessions] + [
        f"{len(sessions)} sessions de cron, coût connu {total:.8f} $, "
        f"{sans_cout} sans coût (table : {table.source})"
    ]
    donnees = {
        "sessions": sessions,
        "total_connu_usd": total,
        "sessions_sans_cout": sans_cout,
        "table": table.source,
    }
    _sortir(args, donnees, lignes)
    return ACCEPTE


def _commun(analyseur: argparse.ArgumentParser) -> None:
    analyseur.add_argument(
        "--config", help="empire.yaml à lire (défaut : résolution du harnais)"
    )
    analyseur.add_argument("--json", action="store_true", help="sortie JSON")


def register(subparsers: Any) -> None:
    flux = subparsers.add_parser("flux", help="le flux d'événements de l'Empire")
    actions = flux.add_subparsers(dest="action", required=True)

    p = actions.add_parser(
        "ecrire", help="écrire un événement (JSON) par la porte unique"
    )
    p.add_argument("--evenement", required=True, help="l'événement, en JSON")
    _commun(p)
    p.set_defaults(func=cmd_ecrire)

    p = actions.add_parser("verifier", help="contrôler les champs de fichiers du flux")
    p.add_argument("fichiers", nargs="+", help="fichiers AAAA-MM-JJ.jsonl")
    _commun(p)
    p.set_defaults(func=cmd_verifier)

    p = actions.add_parser(
        "kanban", help="reporter au flux les changements d'état de carte"
    )
    p.add_argument("--board", help="un seul board (défaut : tous)")
    p.add_argument("--db", help="un kanban.db précis (une copie, par exemple)")
    p.add_argument(
        "--initialiser",
        action="store_true",
        help="mise en service : curseur en fin de table pour un board jamais lu, rien n'est écrit",
    )
    _commun(p)
    p.set_defaults(func=cmd_kanban)

    p = actions.add_parser(
        "couts-cron",
        help="le coût des sessions de cron d'une state.db, lue en lecture seule (J2, A4-9)",
    )
    p.add_argument(
        "--db", required=True, help="la state.db à lire (une copie, par exemple)"
    )
    p.add_argument(
        "--prix",
        help="la table des prix à lire (défaut : celle du module évaluateur)",
    )
    _commun(p)
    p.set_defaults(func=cmd_couts_cron)
