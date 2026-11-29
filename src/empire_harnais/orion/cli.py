"""`empire orion instantane | comparer` (A1-16)."""

from __future__ import annotations

import json
from pathlib import Path

from . import api, comparer, sources


def _instantane(args) -> int:
    try:
        doc = sources.instantane(api.reglages(args.config))
    except ValueError as exc:  # réglages refusés
        print(f"instantané impossible : {exc}")
        return 2
    texte = json.dumps(doc, ensure_ascii=False, indent=2)
    if args.sortie:
        Path(args.sortie).write_text(texte + "\n", encoding="utf-8")
    else:
        print(texte)
    return 1 if any(s["statut"] == "coupee" for s in doc["sources"].values()) else 0


def _comparer(args) -> int:
    try:
        doc = json.loads(Path(args.instantane).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        print("instantané illisible")
        return 2
    if not isinstance(doc, dict) or not isinstance(doc.get("genere_le"), str):
        print("instantané illisible")
        return 2
    try:
        ecarts = comparer.comparer(doc, api.reglages(args.config))
    except ValueError as exc:  # réglages refusés, ou heure de l'instantané illisible
        print(f"comparaison impossible : {exc}")
        return 2
    if not ecarts:
        print("aucun écart")
        return 0
    for e in ecarts:
        print(
            f"{e['source']} {e['chemin']} : affiché {e['affiche']}, source {e['attendu']}"
        )
    return 1


def register(subparsers) -> None:
    p = subparsers.add_parser("orion", help="orion, le dos")
    a = p.add_subparsers(dest="action", required=True)
    i = a.add_parser("instantane")
    i.add_argument("--config")
    i.add_argument("--sortie")
    i.set_defaults(func=_instantane)
    c = a.add_parser("comparer")
    c.add_argument("--config")
    c.add_argument("--instantane", required=True)
    c.set_defaults(func=_comparer)
