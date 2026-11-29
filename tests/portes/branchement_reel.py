"""Le branchement d'I2 dans le vrai Hermes : exécuté par l'interpréteur de la passerelle, jamais
par pytest.

Usage : python -I -B branchement_reel.py <racine hermes-agent> <dossier tests/observateur> <mode>
Mode : `complet` (harnais entier) ou `panne` (harnais introuvable). Variables : HERMES_HOME et
HERMES_KANBAN_HOME temporaires, plugin `empire` copié et activé dans config.yaml.

Le plugin est chargé par le chargeur réel (`discover_plugins`) ; le gestionnaire de plugins
liste ses crochets (`list_plugins`, et `hooks_registered` de chaque plugin chargé,
hermes_cli/plugins_loader.py:620-645). Chaque crochet part par l'appel même de Hermes :
`_dispatch_pre_tool_call_hooks` (model_tools.py:776-790) pour les quatre `pre_tool_call`, la vraie
clôture `kanban_tools._handle_complete` pour `kanban_task_completed` (kanban_db.py:2741-2742,
par `hermes_cli.lifecycle.invoke_hook`). Les cartes, la prise d'un worker `sleep` et la clôture
réutilisent les scénarios de B4 (tests/observateur/scenarios.py). Imprime une ligne JSON.
"""

from __future__ import annotations

import json
import os
import sys

ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: eclair\n---\n\nFaire le rythme.\n"
ENTETE_3 = "---\npatron:\n  etape: 3\n  niveau: operation\n---\n\nInventorier.\n"


def bloquer(outil: str, args: dict, env: dict | None = None) -> str | None:
    from hermes_cli.plugins import _dispatch_pre_tool_call_hooks

    os.environ.update(env or {})
    try:
        message, _ = _dispatch_pre_tool_call_hooks(
            outil, args, task_id="essai-i2", session_id="s-i2", tool_call_id="c-i2",
            turn_id="t-i2", api_request_id="",
        )  # fmt: skip
    finally:
        for nom in env or {}:
            os.environ.pop(nom, None)
    return message


def liste(gestionnaire) -> dict:
    """Ce que le gestionnaire de plugins sait du plugin `empire` et des rappels enregistrés."""
    (plugin,) = [p for p in gestionnaire.list_plugins() if p.get("name") == "empire"]
    (charge,) = [
        p for p in gestionnaire._plugins.values() if p.manifest.name == "empire"
    ]
    rappels = {
        crochet: [
            f"{getattr(cb, '__module__', '?')}.{getattr(cb, '__qualname__', '?')}"
            for cb in gestionnaire._hooks.get(crochet, [])
        ]
        for crochet in ("pre_tool_call", "kanban_task_completed")
    }
    return {
        "plugin": plugin,
        "crochets": list(charge.hooks_registered),
        "rappels": rappels,
    }


def complet(scenarios) -> dict:
    t9 = scenarios.creer("default", "I2 étape 9", ENTETE_9)
    sans = scenarios.creer("default", "I2 inventaire sans artefact", ENTETE_3)
    r = {
        "t9": t9,
        "porte": bloquer("kanban_complete", {"task_id": t9, "summary": "fait"}),
        "irreversible": bloquer(
            "message_agent",
            {"message": "CONTENU-ARG"},
            {"HERMES_PROFILE_NAME": "juriste"},
        ),
        "lecture": bloquer("read_file", {"path": "/etc/hosts"}),
    }
    try:
        scenarios.tic(
            "default", 0
        )  # un worker `sleep` prend la carte (dispatch_once réel)
        r["cloture"] = scenarios.agent_clot("default", sans, {"summary": "fait"})
    finally:
        scenarios.tuer_les_workers()
    r["sans_artefact"] = sans
    return r


def panne() -> dict:
    from hermes_cli.lifecycle import invoke_hook

    return {
        "irreversible": bloquer(
            "message_agent", {}, {"HERMES_PROFILE_NAME": "juriste"}
        ),
        "lecture": bloquer("read_file", {"path": "/etc/hosts"}),
        "terminal": bloquer("terminal", {"command": "ls"}),
        "kanban_create": bloquer(
            "kanban_create", {"title": "x", "assignee": "default"}
        ),
        "observateur": invoke_hook(
            "kanban_task_completed",
            task_id="t_x",
            profile_name="default",
            board="default",
            assignee="default",
            run_id=1,
            summary="CONTENU",
        ),  # fmt: skip
    }


def main(racine: str, observateur: str, mode: str) -> None:
    sys.path.insert(0, racine)
    sys.path.insert(0, observateur)
    from hermes_cli import plugins

    plugins.discover_plugins()
    rapport = {"liste": liste(plugins.get_plugin_manager())}
    if mode == "complet":
        import scenarios

        rapport["resultats"] = complet(scenarios)
    else:
        rapport["resultats"] = panne()
    print(json.dumps(rapport, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:4])
