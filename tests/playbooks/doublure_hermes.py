"""Doublure de `hermes kanban create`, pour éprouver --executer sans créer de vraie carte.

Ce n'est pas une doublure de notre code : elle tient la place de Hermes, que la règle 2
du contrat interdit d'appeler en écriture. Elle reprend la sémantique citée du code
installé (v0.22.5) :
- clé d'idempotence déjà portée par une carte non archivée : on rend cette carte
  (hermes_cli/kanban_db.py:1224-1232) ;
- parent inconnu : erreur (hermes_cli/kanban_db_graph.py:40-42) ;
- statut initial : blocked si demandé, todo si un parent n'est pas fini, sinon ready
  (hermes_cli/kanban_db_graph.py:45-51) ;
- sortie --json : les champs de hermes_cli/kanban_output.py:16-22 (dont id).
L'essai réel est fait par le pilote sur le board chantier (vague 3).

Variables : DOUBLURE_ETAT (fichier JSON de l'état), DOUBLURE_ECHEC (fragment de titre
qui fait échouer la création).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def analyser(argv: list[str]) -> argparse.Namespace:
    racine = argparse.ArgumentParser(prog="hermes")
    racine.add_argument("-p", dest="profil", required=True)
    sous = racine.add_subparsers(dest="commande", required=True)
    kanban = sous.add_parser("kanban")
    kanban.add_argument("--board", required=True)
    actions = kanban.add_subparsers(dest="action", required=True)
    c = actions.add_parser("create")
    c.add_argument("title")
    for option in (
        "--body",
        "--assignee",
        "--idempotency-key",
        "--created-by",
        "--model",
        "--provider",
        "--max-runtime",
        "--workspace",
    ):
        c.add_argument(option)
    c.add_argument("--parent", action="append", default=[])
    c.add_argument("--skill", action="append", default=[])
    c.add_argument("--goal", action="store_true")
    c.add_argument("--goal-max-turns", type=int)
    c.add_argument("--initial-status", choices=["blocked", "running"])
    c.add_argument("--triage", action="store_true")
    c.add_argument("--json", action="store_true")
    return racine.parse_args(argv)


def statut_initial(a: argparse.Namespace, connus: dict) -> str:
    if a.initial_status == "blocked":
        return "blocked"
    if any(connus[p]["status"] != "done" for p in a.parent):
        return "todo"
    return "ready"


def main() -> int:
    a = analyser(sys.argv[1:])
    if a.triage:
        print("doublure : --triage interdit", file=sys.stderr)
        return 3
    echec = os.environ.get("DOUBLURE_ECHEC")
    if echec and echec in a.title:
        print(f"échec simulé : {a.title}", file=sys.stderr)
        return 1
    fichier = Path(os.environ["DOUBLURE_ETAT"])
    etat = json.loads(fichier.read_text(encoding="utf-8")) if fichier.exists() else {}
    cartes = etat.setdefault(a.board, [])
    if a.idempotency_key:
        for t in reversed(cartes):
            if t["idempotency_key"] == a.idempotency_key and t["status"] != "archived":
                print(json.dumps(sortie(t)))
                return 0
    connus = {t["id"]: t for t in cartes}
    inconnus = [p for p in a.parent if p not in connus]
    if inconnus:
        print(f"unknown parent task(s): {', '.join(inconnus)}", file=sys.stderr)
        return 1
    t = {
        "id": f"t_{len(cartes) + 1:04d}",
        "title": a.title,
        "assignee": a.assignee,
        "status": statut_initial(a, connus),
        "created_by": a.created_by,
        "body": a.body,
        "parents": a.parent,
        "idempotency_key": a.idempotency_key,
        "skills": a.skill,
    }
    cartes.append(t)
    fichier.write_text(json.dumps(etat, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(sortie(t)))
    return 0


def sortie(t: dict) -> dict:
    return {
        k: t[k]
        for k in ("id", "title", "assignee", "status", "created_by", "body", "skills")
    }


if __name__ == "__main__":
    sys.exit(main())
