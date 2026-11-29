"""Scénario de HQ (R28) dans le vrai Hermes : exécuté par l'interpréteur de la passerelle, jamais
par pytest. Usage : python -I -B scenarios_hq.py <racine hermes-agent> [<cas> ...] (sans cas
nommé : les quatre).

Variables : HERMES_HOME et HERMES_KANBAN_HOME jetables, comme `scenarios.py`. Chaque écriture du
Tableau passe par le code installé :
- la prise : le vrai `dispatch_once` (hermes_cli/kanban_db_dispatch.py), workers `sleep` passés
  par `spawn_fn` ; chaque carte prise reçoit un espace `scratch` géré sous
  `<HERMES_KANBAN_HOME>/kanban/workspaces/<carte>` ;
- la clôture : `complete_task` appelé en Python (hermes_cli/kanban_db.py:2639-2742), avec la
  preuve de propriété du run (`expected_run_id`) et la marque que l'outil `kanban_complete`
  ajoute (`worker_session_id`, tools/kanban_tools.py:742) ; `artifacts` est dans `metadata`,
  là où l'outil le replie (tools/kanban_tools.py:737-739). La porte du plugin `empire`, un
  `pre_tool_call`, n'est pas sur ce chemin : c'est l'appel direct qui la contourne.
Hermes copie les fichiers déclarés dans `artifacts` vers les pièces jointes, puis efface l'espace
(kanban_db.py:2713, 2917-2995, 2739-2742).

Quatre cartes du patron à l'étape 9, chacune close avec `impossible.md` écrit dans son espace :
« jointe » (sortie valide, `artifacts` au même chemin), « non_jointe » (sortie valide, sans
`artifacts`), « preuve_vide » et « preuve_espaces » (jointes, `preuve` vide ou faite d'espaces).
Imprime une ligne JSON : pour chaque cas, la carte, son espace, s'il existe encore, et le run clos.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

BOARD = "default"
ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: operation\n---\n\nLivrer le rythme du trimestre.\n"
PREUVE = "la liste des quinze outils de l'ensemble kanban, relue"
# (preuve, jointe)
CAS = {
    "jointe": (PREUVE, True),
    "non_jointe": (PREUVE, False),
    "preuve_vide": ("", True),
    "preuve_espaces": ("   \t  ", True),
}
PIDS: list[int] = []
ESPACES: dict[str, str] = {}


def impossible(preuve: str) -> str:
    """`impossible.md` : les champs communs et `impossible: {raison, preuve}`."""
    return (
        "---\n"
        "etape: 9\n"
        "niveau: operation\n"
        "sources: [carte de la demande]\n"
        "impossible:\n"
        "  raison: aucun outil du Tableau ne réécrit le corps d'une carte\n"
        f"  preuve: {json.dumps(preuve, ensure_ascii=False)}\n"
        "---\n\nCorps libre.\n"
    )


def worker_sleep(task, workspace, board=None):
    """Un worker vivant qui ne fait rien : l'espace de travail est noté pour la clôture."""
    proc = subprocess.Popen(
        ["/bin/sleep", "600"],
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    PIDS.append(proc.pid)
    ESPACES[task.id] = str(workspace)
    return proc.pid


def tuer_les_workers() -> None:
    for pid in PIDS:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def tic() -> None:
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import kanban_db_dispatch as kbd

    with kbc.connect_closing(board=BOARD) as conn:
        kbd.dispatch_once(
            conn,
            board=BOARD,
            spawn_fn=worker_sleep,
            max_spawn=None,
            max_in_progress=None,
            failure_limit=2,
            stale_timeout_seconds=0,
            reconcile_orphans=True,
            default_assignee=None,
            max_in_progress_per_profile=None,
        )


def creer(titre: str) -> str:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board=BOARD) as conn:
        return kb.create_task(
            conn, title=titre, body=ENTETE_9, assignee="default", board=BOARD
        )


def clore(carte: str, preuve: str, jointe: bool) -> dict:
    """`impossible.md` écrit dans l'espace de la carte, puis `complete_task` en Python."""
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    sortie = Path(ESPACES[carte]) / "impossible.md"
    sortie.write_text(impossible(preuve), encoding="utf-8")
    metadata: dict = {
        "patron": {"sortie": str(sortie)},
        "worker_session_id": f"seance-{carte}",
    }
    if jointe:
        metadata["artifacts"] = [str(sortie)]
    with kbc.connect_closing(board=BOARD) as conn:
        run = int(kb.get_task(conn, carte).current_run_id)
        fini = kb.complete_task(
            conn,
            carte,
            summary="impossible, voici pourquoi",
            metadata=metadata,
            expected_run_id=run,
        )
    return {
        "carte": carte,
        "espace": ESPACES[carte],
        "sortie": str(sortie),
        "run": run,
        "fini": bool(fini),
        "espace_existe": Path(ESPACES[carte]).exists(),
    }


def main() -> None:
    sys.path.insert(0, sys.argv[1])
    noms = sys.argv[2:] or list(CAS)
    inconnus = [n for n in noms if n not in CAS]
    if inconnus:
        raise SystemExit(f"cas inconnu : {', '.join(inconnus)}")
    ids = {nom: creer(f"Livrer, cas {nom}") for nom in noms}
    try:
        tic()
        vu = {nom: clore(ids[nom], *CAS[nom]) for nom in noms}
    finally:
        tuer_les_workers()
    print(json.dumps(vu, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
