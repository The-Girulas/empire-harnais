"""Scénarios de l'observateur dans le vrai Hermes : exécutés par l'interpréteur de la
passerelle, jamais par pytest. Usage : python -I -B scenarios.py <racine hermes-agent> <nom>.

Variables : HERMES_HOME et HERMES_KANBAN_HOME jetables (le Tableau vit sous
HERMES_KANBAN_HOME, hermes_cli/kanban_db.py:400-408). Chaque écriture du Tableau passe par
le code installé :
- worker : le vrai `dispatch_once` (hermes_cli/kanban_db_dispatch.py:1981-1995), workers `sleep`
  passés par `spawn_fn`, comme l'essai de liveness d'A7 ;
- agent simulé : l'outil réel `kanban_complete` (tools/kanban_tools.py:725-752) avec
  l'environnement que le répartiteur donne à un worker (kanban_db_dispatch.py:2812-2852) et
  l'identifiant de séance que pose l'agent (gateway/session_context.py:81-92) ;
- Desktop : le gestionnaire réel du tableau de bord, `done` (plugins/kanban/dashboard/
  plugin_api.py:595-596), que le Desktop appelle (apps/desktop/src/plugins/kanban/api.ts:3, 440) ;
- ligne de commande : le gestionnaire réel de `hermes kanban complete` (hermes_cli/kanban.py:895-944).
Imprime une ligne JSON : les identifiants des cartes et ce que le scénario a vu.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ENTETE = "---\npatron:\n  etape: 3\n  niveau: operation\n---\n\nInventorier les ressources.\n"
SORTIE_3 = """---
etape: 3
niveau: operation
sources: [carte de la demande]
outils:
  etat_ressources: inventaire fait
ressources:
  - {nom: agenda partagé, categorie: outils, etat: à jour}
besoins:
  - {besoin: voir les créneaux libres, couverture: agenda partagé}
  - {besoin: un avis extérieur, couverture: manque}
---

Corps libre.
"""
PIDS: list[int] = []
ESPACES: dict[str, str] = {}


def worker_sleep(task, workspace, board=None):
    """Un worker vivant qui ne fait rien : l'espace de travail est noté pour l'agent simulé."""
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


def tic(board: str, stale: int):
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import kanban_db_dispatch as kbd

    # Mêmes arguments que gateway/kanban_watchers_dispatcher.py:186-196, sauf le délai stale.
    with kbc.connect_closing(board=board) as conn:
        return kbd.dispatch_once(
            conn,
            board=board,
            spawn_fn=worker_sleep,
            max_spawn=None,
            max_in_progress=None,
            failure_limit=2,
            stale_timeout_seconds=stale,
            reconcile_orphans=True,
            default_assignee=None,
            max_in_progress_per_profile=None,
        )


def creer(board: str, titre: str, corps: str | None) -> str:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board=board) as conn:
        return kb.create_task(
            conn, title=titre, body=corps, assignee="default", board=board
        )


def run_courant(board: str, carte: str) -> int:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board=board) as conn:
        return int(kb.get_task(conn, carte).current_run_id)


def agent_clot(board: str, carte: str, args: dict) -> dict:
    """L'outil kanban_complete, appelé dans l'environnement d'un worker de cette carte."""
    from tools import kanban_tools

    env = {
        "HERMES_KANBAN_TASK": carte,
        "HERMES_KANBAN_RUN_ID": str(run_courant(board, carte)),
        "HERMES_KANBAN_BOARD": board,
        "HERMES_SESSION_ID": f"seance-{carte}",
    }
    os.environ.update(env)
    try:
        return json.loads(kanban_tools._handle_complete(args))
    finally:
        for nom in env:
            os.environ.pop(nom, None)


def desktop_clot(board: str, carte: str) -> bool:
    from hermes_cli import kanban_db_connect as kbc
    from plugins.kanban.dashboard import plugin_api

    class Charge:  # les champs que le gestionnaire lit (UpdateTaskBody)
        result = None
        summary = "clos depuis le Desktop"
        metadata = None

    with kbc.connect_closing(board=board) as conn:
        return bool(plugin_api._STATUS_HANDLERS["done"](conn, carte, Charge()))


def cli_clot(board: str, carte: str) -> int:
    from hermes_cli.kanban import build_parser, kanban_command

    analyseur = argparse.ArgumentParser(prog="hermes")
    build_parser(analyseur.add_subparsers(dest="command"))
    argv = [
        "kanban",
        "--board",
        board,
        "complete",
        carte,
        "--summary",
        "clos au terminal",
    ]
    return int(kanban_command(analyseur.parse_args(argv)) or 0)


def clotures(board: str) -> dict:
    """Une clôture par voie : agent sans artefact, agent avec, hors patron, Desktop, terminal."""
    ids = {
        "agent_sans": creer(board, "Inventaire sans artefact", ENTETE),
        "agent_avec": creer(board, "Inventaire avec artefact", ENTETE),
        "hors_patron": creer(board, "Carte ordinaire", "Une carte ordinaire."),
    }
    try:
        tic(board, 0)
        sortie = Path(ESPACES[ids["agent_avec"]]) / "inventaire.md"
        sortie.write_text(SORTIE_3, encoding="utf-8")
        vu = {
            "agent_sans": agent_clot(board, ids["agent_sans"], {"summary": "fait"}),
            "agent_avec": agent_clot(
                board,
                ids["agent_avec"],
                {
                    "summary": "fait",
                    "metadata": {"patron": {"sortie": str(sortie)}},
                    "artifacts": [str(sortie)],
                },
            ),
            "hors_patron": agent_clot(board, ids["hors_patron"], {"summary": "fait"}),
        }
    finally:
        tuer_les_workers()
    ids["desktop"] = creer(board, "Close au Desktop", ENTETE)
    ids["cli"] = creer(board, "Close au terminal", ENTETE)
    vu["desktop"] = desktop_clot(board, ids["desktop"])
    vu["cli"] = cli_clot(board, ids["cli"])
    return {"ids": ids, "vu": vu, "sortie_scratch": str(sortie)}


def stale(board: str) -> dict:
    """Quatre cartes figées, quatre tics : un tic relève les runs « stale » et relance leurs
    cartes (detect_stale_running, puis le lancement). Une carte créée avant le premier tic
    finit 3 « stale » de suite (« trois », « triage ») ; créée après le premier, 2 (« deux »).
    « une » : 1 stale, puis un run qui bat, puis fini. « triage » : un blocage sans type levé
    avant, le prochain même blocage partirait en triage."""
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_boards as kbb
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import kanban_db_dispatch as kbd

    kbb.create_board(board)
    ids = {
        nom: creer(board, nom, f"Carte {nom}.") for nom in ("trois", "une", "triage")
    }
    with kbc.connect_closing(board=board) as conn:
        kb.block_task(conn, ids["triage"], reason="essai")
        kb.unblock_task(conn, ids["triage"])
    tics = []
    try:
        for i in range(4):
            r = tic(board, 1)
            tics.append({"stale": r.stale, "lances": [t for t, _, _ in r.spawned]})
            if i == 0:  # lancée au tic suivant : un « stale » de moins que « trois »
                ids["deux"] = creer(board, "deux", "Carte deux.")
            if i == 1:  # après son premier stale, le run relancé de « une » bat
                with kbc.connect_closing(board=board) as conn:
                    kbd.heartbeat_worker(conn, ids["une"], note="vivant")
            time.sleep(1.3)
        with kbc.connect_closing(board=board) as conn:
            fini = kb.complete_task(
                conn,
                ids["une"],
                summary="fini",
                expected_run_id=kb.get_task(conn, ids["une"]).current_run_id,
            )
    finally:
        tuer_les_workers()
    return {"ids": ids, "tics": tics, "une_finie": fini}


def reprendre(board: str, carte: str) -> dict:
    """La carte (une fille de l'observateur) prise par un worker, puis close sans artefact."""
    try:
        tic(board, 0)
        vu = agent_clot(board, carte, {"summary": "fait"})
    finally:
        tuer_les_workers()
    return {"carte": carte, "vu": vu, "run": vu.get("run_id")}


BORNES = {"max_runtime_seconds": 300, "max_retries": 1,
          "model_override": "z-ai/glm-5.3-flash", "provider_override": "openrouter"}  # fmt: skip


def creer_bornee(board: str, titre: str, corps: str) -> str:
    """Une carte bornée comme une Quête (V3) : durée, reprises, modèle épinglé."""
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board=board) as conn:
        return kb.create_task(
            conn, title=titre, body=corps, assignee="default", board=board, **BORNES
        )


def hors_outil(board: str) -> dict:
    """W2 : des cartes du patron prises par un worker (vrai dispatch_once, worker sleep), puis
    closes hors de l'outil kanban_complete par le gestionnaire réel du PATCH du tableau de bord,
    `force=True` (plugins/kanban/dashboard/plugin_api.py:594-596, 692-702), la voie HTTP d'un
    agent ou d'un script ; et une carte jamais prise, close de même (clôture humaine)."""
    ids = {
        "bornee": creer_bornee(board, "Inventaire borné", ENTETE),
        "nue": creer(board, "Inventaire sans bornes", ENTETE),
    }
    try:
        tic(board, 0)
        vu = {nom: desktop_clot(board, carte) for nom, carte in ids.items()}
    finally:
        tuer_les_workers()
    ids["jamais_prise"] = creer(board, "Close sans worker", ENTETE)
    vu["jamais_prise"] = desktop_clot(board, ids["jamais_prise"])
    return {"ids": ids, "vu": vu}


def lancement_refuse(task, workspace, board=None):
    """Un lancement de worker qui échoue : le dispatcher le compte comme échec (spawn_failed)."""
    raise RuntimeError("lancement refusé (essai)")


def diagnostics(board: str) -> dict:
    """W2 (R62) : une carte dont le lancement échoue deux fois ; le disjoncteur de Hermes la
    bloque (failure_limit 2, `_record_task_failure`, hermes_cli/kanban_db_dispatch.py:1372-1420)
    et `kanban diagnostics` la signale (repeated_failures, hermes_cli/kanban_diagnostics.py:439)."""
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import kanban_db_dispatch as kbd

    carte = creer(board, "Carte qui échoue au lancement", "Rien.")
    for _ in range(3):
        with kbc.connect_closing(board=board) as conn:
            kbd.dispatch_once(
                conn, board=board, spawn_fn=lancement_refuse, failure_limit=2
            )
    return {"carte": carte}


def attendre_le_tic(delai: float = 60) -> bool:
    """Le passage du tic tourne en fond (flux.tic.fond) : attendre qu'il ait fini."""
    from hermes_cli import plugins

    rappels = plugins.get_plugin_manager()._hooks.get("on_kanban_dispatch_tick", [])
    return all(r.__self__.tic.attendre(delai) for r in rappels)


def vie(board: str) -> dict:
    """W2 : le flux et l'observateur tournent seuls. Le plugin empire-observateur est chargé par
    le chargeur réel (config.yaml du HERMES_HOME jetable) ; chaque passage part du vrai crochet
    `on_kanban_dispatch_tick`, émis par le vrai `dispatch_once` (hermes_cli/kanban_db_dispatch.py:
    2020-2037) que la passerelle lance toutes les `dispatch_interval_seconds` ; ici, sans
    passerelle, chaque tic est lancé à la main (`tic`). Une carte vit : créée, prise, close par
    l'outil de son worker, archivée ; une carte du patron est close hors de l'outil pendant son
    run ; enfin une carte archivée juste avant son board (`remove_board`, archive)."""
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_boards as kbb
    from hermes_cli import kanban_db_connect as kbc
    from hermes_cli import plugins

    plugins.discover_plugins()
    kbb.create_board(board)
    ids, tics = {"vie": creer(board, "Une carte ordinaire", "Une carte ordinaire.")}, []
    try:
        tics.append(tic(board, 0).spawned)  # prise par un worker sleep
        vu = {"vie": agent_clot(board, ids["vie"], {"summary": "fait"})}
        tics.append(tic(board, 0).spawned)
        with kbc.connect_closing(board=board) as conn:
            vu["archivee"] = kb.archive_task(conn, ids["vie"])
        ids["patron"] = creer_bornee(board, "Inventaire du patron", ENTETE)
        tics.append(
            tic(board, 0).spawned
        )  # le passage lit l'archivage, la prise du patron
        vu["patron"] = desktop_clot(board, ids["patron"])  # hors outil, run ouvert
        tics.append(tic(board, 0).spawned)  # le passage rattrape la clôture hors outil
        attendre_le_tic()
        ids["course"] = creer(board, "Archivée juste avant son board", "Rien.")
        tics.append(tic(board, 0).spawned)
        attendre_le_tic()
        with kbc.connect_closing(board=board) as conn:
            vu["course"] = kb.archive_task(conn, ids["course"])
        vu["board_retire"] = kbb.remove_board(board, archive=True)["action"]
        tics.append(
            tic("default", 0).spawned
        )  # un tic d'un autre board finit l'archive
        vu["fini"] = attendre_le_tic()
        tics.append(tic("default", 0).spawned)  # second passage : rien de neuf
        vu["fini_2"] = attendre_le_tic()
    finally:
        tuer_les_workers()
    return {"ids": ids, "vu": vu, "tics": [[str(x[0]) for x in t] for t in tics]}


def main() -> None:
    sys.path.insert(0, sys.argv[1])
    nom = sys.argv[2]
    if nom == "clotures":
        rapport = clotures("default")
    elif nom == "stale":
        rapport = stale("chantier")
    elif nom == "tout":
        rapport = {"clotures": clotures("default"), "stale": stale("chantier")}
    elif nom == "hors_outil":
        rapport = hors_outil("default")
    elif nom == "vie":
        rapport = vie("chantier")
    elif nom == "diagnostics":
        rapport = diagnostics("default")
    elif nom == "reprendre":
        rapport = reprendre(sys.argv[3], sys.argv[4])
    else:
        raise SystemExit(f"scénario inconnu : {nom}")
    print(json.dumps(rapport, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
