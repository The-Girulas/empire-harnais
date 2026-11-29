"""Essai dans le vrai Hermes : exécuté par l'interpréteur de la passerelle, jamais par pytest.

Usage : python -I -B hermes_reel.py <racine hermes-agent> <portes|panne> <dossier d'essai>
Variables : HERMES_HOME (temporaire : plugin `empire` copié et activé dans config.yaml).

Le plugin est chargé par le chargeur réel de Hermes (`discover_plugins`), les cartes sont
écrites par le vrai `kanban_db.create_task` (hermes_cli/kanban_db.py:1156-1170) dans le Tableau
du HERMES_HOME temporaire, et chaque crochet part par `_dispatch_pre_tool_call_hooks`, l'appel
même de la boucle d'agent (model_tools.py:776-790 ; agent/tool_executor.py:671-684). Les
commentaires se relisent par `kanban_db.list_comments` (1699-1700). Imprime une ligne JSON.
"""

from __future__ import annotations

import base64
import json
import os
import sys
from pathlib import Path

ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: eclair\n---\n\nFaire le rythme.\n"
REGISTRE = (
    "---\nregistre: decisions\nredacteur: juriste\nrelecture: hebdomadaire\n"
    "lecteurs: [tous]\n---\n\nLignes.\n"
)


def sortie_9(dossier: Path, tour: int) -> Path:
    """Une sortie valide de l'étape 9 au niveau eclair (tests/patron/exemples.py, sortie_9)."""
    livrable = dossier / "rythme.md"
    livrable.write_text("le rythme\n", encoding="utf-8")
    texte = (
        "---\netape: 9\nniveau: eclair\nsources: [carte de la demande]\n"
        f"tour: {tour}\noutils:\n  tests_avant: vus rouges\n  carnet_de_marche: tenu\n"
        "  enlisement_budgets_releve: budget suivi\n  assemblage: carte d'assemblage\n"
        f"livrables:\n- nom: rythme\n  chemin: {livrable}\npreuves:\n- nature: commande\n"
        "  reference: test -f rythme.md\n  vue_rouge: sortie 1 avant\n"
        "  vue_verte: sortie 0 après\nestimation_courante: fini\nchangements_perimetre: []\n"
        "---\n\nCorps libre.\n"
    )
    chemin = dossier / f"sortie-tour{tour}.md"
    chemin.write_text(texte, encoding="utf-8")
    return chemin


def bloquer(outil: str, args: dict) -> str | None:
    from hermes_cli.plugins import _dispatch_pre_tool_call_hooks

    message, _ = _dispatch_pre_tool_call_hooks(
        outil,
        args,
        task_id="essai-b1",
        session_id="s-essai",
        tool_call_id="c-essai",
        turn_id="t-essai",
        api_request_id="",
    )
    return message


def cartes() -> tuple[str, str]:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board="default") as conn:
        t9 = kb.create_task(
            conn, title="B1 étape 9", body=ENTETE_9, assignee="redacteur-essai"
        )
        libre = kb.create_task(
            conn, title="B1 libre", body="Carte ordinaire.", assignee="redacteur-essai"
        )
    return t9, libre


def comme_worker(t9: str):
    from hermes_cli import kanban_db as kb

    return {
        "HERMES_KANBAN_TASK": t9,
        "HERMES_KANBAN_BOARD": "default",
        "HERMES_KANBAN_DB": str(kb.kanban_db_path(board="default")),
        "HERMES_KANBAN_RUN_ID": "1",
    }


def scenario_portes(dossier: Path) -> dict:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    t9, libre = cartes()
    r: dict = {"t9": t9}
    r["sans_artefact"] = bloquer("kanban_complete", {"task_id": t9, "summary": "fait"})
    r["hors_patron"] = bloquer("kanban_complete", {"task_id": libre, "summary": "fait"})
    # Depuis l'intégration de la vague 2 (bf651a5), le patron (V2-1) refuse une clôture dont
    # `metadata.patron` n'est pas `fin.metadonnees(...)["patron"]` (V21-3 ; arbitrage 9 du
    # pilote, [source privée] de la campagne) : étape, sortie et
    # état, nul pour une sortie d'Éclair sans passation.
    meta = lambda tour: {
        "patron": {"etape": 9, "sortie": str(sortie_9(dossier, tour)), "etat": None}
    }
    r["tour_ment"] = bloquer(
        "kanban_complete", {"task_id": t9, "summary": "x", "metadata": meta(1)}
    )
    r["avec_artefact"] = bloquer(
        "kanban_complete", {"task_id": t9, "summary": "x", "metadata": meta(3)}
    )
    commande = {"command": f"hermes kanban complete {t9} --summary fini"}
    os.environ.update(comme_worker(t9))
    r["terminal_worker"] = bloquer("terminal", commande)
    # Une commande décodée à l'exécution (« hermes kanban complete <t9> ») : refusée.
    decodee = base64.b64encode(f"hermes kanban complete {t9}".encode()).decode()
    eval_ = {"command": f'eval "$(echo {decodee} | base64 -d)"'}
    r["eval_worker"] = bloquer("terminal", eval_)
    # En worker, un board= explicite reste épinglé (kanban_db.py:553) : refusé, sans artefact.
    r["board_explicite_worker"] = bloquer(
        "kanban_complete", {"summary": "x", "board": "autre"}
    )
    for cle in comme_worker(t9):
        os.environ.pop(cle, None)
    r["terminal_hors_worker"] = bloquer("terminal", commande)
    r["assignation_essai"] = bloquer(
        "kanban_create",
        {"title": "fille", "assignee": "chasseur-essai", "board": "default"},
    )
    registre = dossier / "decisions.md"
    registre.write_text(REGISTRE, encoding="utf-8")
    r["registre"] = bloquer("write_file", {"path": str(registre), "content": "x"})
    r["lecture"] = bloquer("read_file", {"path": str(registre)})
    with kbc.connect_closing(board="default") as conn:
        r["commentaires"] = [(c.author, c.body) for c in kb.list_comments(conn, t9)]
    return r


def scenario_panne(_dossier: Path) -> dict:
    """Harnais introuvable : la carte visée est lue par Hermes seul ; une carte libre passe."""
    t9, libre = cartes()
    r = {
        "kanban_complete": bloquer(
            "kanban_complete", {"task_id": "t_x", "summary": "x"}
        ),
        "carte_libre": bloquer("kanban_complete", {"task_id": libre, "summary": "x"}),
        "revue_libre": bloquer(
            "kanban_request_review", {"task_id": libre, "summary": "x"}
        ),
        "carte_patron": bloquer("kanban_complete", {"task_id": t9, "summary": "x"}),
        "creation": bloquer("kanban_create", {"title": "x", "assignee": "redacteur"}),
        "read_file": bloquer("read_file", {"path": "/etc/hosts"}),
        "terminal_hors_worker": bloquer("terminal", {"command": "ls"}),
    }
    os.environ.update(comme_worker(libre))
    r["worker_libre"] = bloquer("kanban_complete", {"summary": "fini"})
    r["worker_libre_board"] = bloquer(
        "kanban_complete", {"summary": "fini", "board": "autre"}
    )
    r["worker_terminal"] = bloquer("terminal", {"command": "ls"})
    for cle in comme_worker(libre):
        os.environ.pop(cle, None)
    return r


def main(racine: str, mode: str, dossier: str) -> None:
    sys.path.insert(0, racine)
    from hermes_cli import plugins

    plugins.discover_plugins()
    gestionnaire = plugins.get_plugin_manager()
    charges = [p for p in gestionnaire.list_plugins() if p.get("name") == "empire"]
    scenario = scenario_portes if mode == "portes" else scenario_panne
    resultats = scenario(Path(dossier))
    rappels = len(gestionnaire._hooks.get("pre_tool_call", []))
    print(
        json.dumps(
            {"plugins": charges, "rappels": rappels, "resultats": resultats},
            default=str,
        )
    )


if __name__ == "__main__":
    main(*sys.argv[1:4])
