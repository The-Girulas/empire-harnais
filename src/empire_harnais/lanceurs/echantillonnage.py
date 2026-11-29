"""M2-1 · Le lanceur de l'échantillonnage du Contrôleur (R68), sans argument.

`profils/default/scripts/controle/echantillonner.py` lancé sans argument appelle
`principal(__file__)`. Le passage est celui d'A3 (`controle.routine.passage`), avec :
- la base `<chemins.hermes>/kanban/boards/<boards.campagne>/kanban.db`, lue en lecture seule ;
- le curseur, l'historique et les consignes sous `<dossier d'état>/controle/` ;
- la graine du système, et l'action comme avec `--executer` ;
- `--releves` : `releve.dossier`, tilde développé, que `controle.lire_releves` lit (V24-4) ;
- chaque commande qui commence par `<commandes.hermes> -p <profil du foyer> kanban --board
  <board> create`.

Avant tout : le foyer (code 2), le board (code 2), puis la garde (code 1) quand le profil du
foyer est hors de `garde.profils_en_service` et que `profils.controleur` y est. Une base absente
rend 0, un plan à `lues: 0`, et rien n'est écrit.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from empire_harnais import config
from empire_harnais.controle import routine

from . import commun

CONTROLE = "controle"
CURSEUR = "curseur.json"
HISTORIQUE = "historique.jsonl"
CONSIGNES = "consignes"


def base_du_board(reglages: dict[str, Any], board: str) -> Path:
    """`<chemins.hermes>/kanban/boards/<board>/kanban.db` (flux/defauts.yaml, `kanban.boards`)."""
    hermes = config.chemin_reglage(reglages, "chemins.hermes")
    return hermes / "kanban" / "boards" / board / "kanban.db"


def _plan_vide(board: str, base: Path) -> dict[str, Any]:
    return {
        "executer": True,
        "board": board,
        "lues": 0,
        "tirees": [],
        "paquets": [],
        "commandes": [],
        "notes": [f"base absente : {base} ; rien n'est lu ni écrit"],
    }


def passage(ctx: commun.Contexte, board: str) -> tuple[dict[str, Any], int]:
    """Le passage d'A3, agissant, sous le dossier d'état du foyer."""
    base = base_du_board(ctx.reglages, board)
    if not base.is_file():
        return _plan_vide(board, base), 0
    dossier = ctx.etat / CONTROLE
    ctx.etat.mkdir(parents=True, exist_ok=True, mode=0o700)
    dossier.mkdir(exist_ok=True, mode=0o700)
    args = argparse.Namespace(
        db=str(base),
        board=board,
        curseur=str(dossier / CURSEUR),
        historique=str(dossier / HISTORIQUE),
        consignes=str(dossier / CONSIGNES),
        graine=None,
        executer=True,
        verdict=None,
        releves=str(config.chemin_reglage(ctx.reglages, "releve.dossier")),
    )
    # `routine.passage` forme `[*commandes.hermes, "kanban", ...]` : le profil du foyer entre
    # en tête par la commande, sans toucher au code d'A3.
    hermes = [*config.commande_hermes(ctx.reglages), "-p", ctx.profil]
    reglages = config.fusionner(ctx.reglages, {"commandes": {"hermes": hermes}})
    return routine.passage(args, reglages)


def principal(fichier: str | Path) -> int:
    """Codes : 0 accepté, 1 refusé ou commande ratée, 2 erreur d'usage ou d'environnement."""
    reglages = None
    try:
        ctx = commun.contexte(fichier)
        reglages = ctx.reglages
        board = commun.board_de_campagne(reglages)
        controleur = str(config.valeur(reglages, "profils.controleur"))
        commun.garder(ctx.profil, controleur, reglages)
        plan, code = passage(ctx, board)
    except commun.Arret as arret:
        commun.dire(f"echantillonner : {arret}", reglages, sys.stderr)
        return arret.code
    except (KeyError, ValueError, OSError, sqlite3.Error) as e:
        commun.dire(
            json.dumps({"erreur": f"{type(e).__name__} : {e}"}, ensure_ascii=False),
            reglages,
            sys.stderr,
        )
        return commun.REFUS
    commun.dire(json.dumps(plan, ensure_ascii=False, indent=2), reglages)
    return code
