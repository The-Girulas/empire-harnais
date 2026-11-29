"""Les plugins `empire` et `empire-observateur` dans un processus qui sert plusieurs profils (V1) :
exécuté par l'interpréteur de la passerelle, jamais par pytest.

Usage : python -I -B multi_profil_reel.py <racine hermes-agent> <plan.json>
Variables : HERMES_HOME et HERMES_KANBAN_HOME, la racine de Hermes de l'essai (temporaire), dont
`profiles/<nom>/` porte les plugins copiés, réglés et activés (tests/portes/hermes_isole.py).

La portée d'un profil est posée comme la passerelle la pose pour chaque tour routé :
`gateway.run._profile_runtime_scope` (gateway/run.py:1802-1835), qui pose la surcharge de foyer
(`set_hermes_home_override`, hermes_constants.py:26-32), ici sans lire aucun secret
(`prepared_secret_scope={}`). Sous cette portée, `discover_plugins()` charge les plugins du
profil dans son propre gestionnaire (hermes_cli/plugins.py:1663-1682), comme
`_load_secondary_profile_config` de la passerelle (gateway/run_adapters.py:1067-1101), et chaque
crochet part par l'appel même de Hermes : `_dispatch_pre_tool_call_hooks` (model_tools.py:776-790),
`model_tools._emit_post_tool_call_hook` (model_tools.py:674-696), `lifecycle.invoke_hook` pour
`kanban_task_completed` (kanban_db.py:153-162). Un seul processus Python pour tous les profils.

Modes (clé `mode` du plan) :
- `deux` : les profils de `ordre` chargés dans cet ordre, puis chacun joue les mêmes appels ;
- `un` : un profil ; `panne_get_config` vrai : `PluginContext.get_config` lève (panne injectée
  dans Hermes, hermes_cli/plugins.py:265-275), pour éprouver le repli de `register()` ;
- `modules` : les modules du harnais sans les plugins (`configurer` puis crochet) sous la portée
  de chaque profil, et d'un foyer jamais réglé.
Imprime une ligne JSON.
"""

from __future__ import annotations

import contextlib
import json
import logging
import sys
from pathlib import Path

ENTETE_9 = "---\npatron:\n  etape: 9\n  niveau: eclair\n---\n\nFaire le rythme.\n"
PLUGINS = ("empire", "empire-observateur")
CROCHETS = (
    "pre_tool_call",
    "kanban_task_completed",
    "post_tool_call",
    "post_api_request",
)


class Journal(logging.Handler):
    """Les avertissements des plugins et du harnais, pour les relire dans le rapport."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.lignes: list[str] = []

    def emit(self, record):
        if record.name.startswith(("hermes_plugins", "empire_harnais")):
            self.lignes.append(f"{record.name}: {record.getMessage()}")


def racine() -> Path:
    import os

    return Path(os.environ["HERMES_HOME"])


@contextlib.contextmanager
def portee(nom: str):
    from gateway.run import _profile_runtime_scope

    with _profile_runtime_scope(racine() / "profiles" / nom, prepared_secret_scope={}):
        yield


def charger(nom: str) -> None:
    from hermes_cli import plugins

    with portee(nom):
        plugins.discover_plugins()


def rappels(nom: str) -> dict:
    """Ce que le gestionnaire du profil sait des deux plugins et de leurs rappels."""
    from hermes_cli import plugins

    with portee(nom):
        gestionnaire = plugins.get_plugin_manager()
        etats = {
            p.manifest.name: {"enabled": p.enabled, "error": p.error}
            for p in gestionnaire._plugins.values()
            if p.manifest.name in PLUGINS
        }
        noms = {
            crochet: [
                f"{getattr(cb, '__module__', '?')}.{getattr(cb, '__qualname__', '?')}"
                for cb in gestionnaire._hooks.get(crochet, [])
            ]
            for crochet in CROCHETS
        }
    return {"plugins": etats, "rappels": noms}


def bloquer(outil: str, args: dict) -> str | None:
    from hermes_cli.plugins import _dispatch_pre_tool_call_hooks

    message, _ = _dispatch_pre_tool_call_hooks(
        outil, args, task_id="essai-v1", session_id="s-v1", tool_call_id="c-v1",
        turn_id="t-v1", api_request_id="",
    )  # fmt: skip
    return message


def observer_outil() -> None:
    import model_tools

    model_tools._emit_post_tool_call_hook(
        function_name="read_file",
        function_args={"path": "CONTENU-ARG"},
        result='{"contenu": "CONTENU-RESULTAT"}',
        session_id="s-v1",
        duration_ms=3,
    )


def fin_de_carte(carte: str, nom: str) -> list:
    from hermes_cli.lifecycle import invoke_hook

    return invoke_hook(
        "kanban_task_completed", task_id=carte, profile_name=nom, board="default",
        assignee="default", run_id=None, summary="CONTENU",
    )  # fmt: skip


def creer_carte(titre: str) -> str:
    from hermes_cli import kanban_db as kb
    from hermes_cli import kanban_db_connect as kbc

    with kbc.connect_closing(board="default") as conn:
        return kb.create_task(
            conn, title=titre, body=ENTETE_9, assignee="default", board="default"
        )


def juger(nom: str, carte: str) -> dict:
    """Les mêmes appels pour chaque profil : leurs verdicts."""
    with portee(nom):
        return {
            "envoi": bloquer("essai_envoyer", {"texte": "CONTENU-ARG"}),
            "message": bloquer("message_agent", {"message": "CONTENU-ARG"}),
            "cloture": bloquer(
                "kanban_complete", {"task_id": carte, "summary": "fait"}
            ),
            "creation": bloquer("kanban_create", {"title": "x", "assignee": "default"}),
            "lecture": bloquer("read_file", {"path": "/etc/hosts"}),
        }


def observer(nom: str, carte: str) -> dict:
    """Une ligne de flux par l'observateur du flux, une clôture vue par l'observateur de fin de
    carte : ce qu'ils écrivent dépend des réglages du profil."""
    with portee(nom):
        observer_outil()
        return {"fin_de_carte": fin_de_carte(carte, nom)}


def deux(plan: dict) -> dict:
    ordre = plan["ordre"]
    carte = creer_carte("V1 étape 9 sans artefact")
    for nom in ordre:
        charger(nom)
    sortie = {"carte": carte, "rappels": {nom: rappels(nom) for nom in ordre}}
    sortie["premier_passage"] = {nom: juger(nom, carte) for nom in ordre}
    sortie["second_passage"] = {nom: juger(nom, carte) for nom in reversed(ordre)}
    sortie["observe"] = {nom: observer(nom, carte) for nom in ordre}
    return sortie


def un(plan: dict) -> dict:
    nom = plan["profil"]
    if plan.get("panne_get_config"):
        from hermes_cli.plugins import PluginContext

        def get_config(self, key, default=None):
            raise RuntimeError("get_config en panne (essai V1)")

        PluginContext.get_config = get_config
    carte = creer_carte("V1 étape 9")
    charger(nom)
    sortie = {"carte": carte, "rappels": rappels(nom)}
    sortie["verdicts"] = juger(nom, carte)
    sortie["observe"] = observer(nom, carte)
    return sortie


def modules(plan: dict) -> dict:
    """Les modules du harnais seuls, sous la portée de chaque profil, dans `ordre`."""
    sys.path.insert(0, plan["harnais_src"])
    from empire_harnais.irreversible import crochets as irreversible
    from empire_harnais.irreversible import reglages
    from empire_harnais.observateur import crochets as observateur

    carte = creer_carte("V1 modules")
    for nom in plan["ordre"]:
        with portee(nom):
            irreversible.configurer(plan["config"][nom])
            observateur.configurer(plan["config"][nom])
    sortie: dict = {"carte": carte, "verdicts": {}, "foyers": {}}
    for nom in [*plan["ordre"], plan["jamais_regle"]]:
        with portee(nom):
            sortie["foyers"][nom] = getattr(reglages, "foyer", lambda: None)()
            sortie["verdicts"][nom] = {
                "envoi": irreversible.pre_tool_call(tool_name="essai_envoyer", args={}),
                "panne": reglages.lire()[2],
                "fin_de_carte": observateur.kanban_task_completed(
                    task_id=carte, board="default", run_id=None, summary="CONTENU"
                ),
            }
    return sortie


def main(racine_hermes: str, chemin_plan: str) -> None:
    sys.path.insert(0, racine_hermes)
    journal = Journal()
    logging.getLogger().addHandler(journal)
    plan = json.loads(Path(chemin_plan).read_text(encoding="utf-8"))
    jouer = {"deux": deux, "un": un, "modules": modules}[plan["mode"]]
    sortie = jouer(plan)
    sortie["journal"] = journal.lignes
    print(json.dumps(sortie, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main(*sys.argv[1:3])
