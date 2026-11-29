"""Essai dans le vrai Hermes : exécuté par l'interpréteur de la passerelle, jamais par pytest.

Usage : python -I -B hermes_reel.py <racine hermes-agent>
Variables : HERMES_HOME (temporaire, plugin copié et activé dans config.yaml).

Le plugin empire-observateur est chargé par le chargeur réel de Hermes
(hermes_cli/plugins.py:1719-1727), puis chaque crochet part par le code réel qui
l'émet en production :
- post_tool_call : model_tools._emit_post_tool_call_hook (model_tools.py:674-696) ;
- subagent_stop : tools.delegate_tool_results._fire_subagent_stop_hooks (380-389) ;
- subagent_start : hermes_cli.lifecycle.invoke_hook avec les arguments de
  tools/delegate_tool.py:355-359 (l'émetteur exige un agent parent complet) ;
- on_session_finalize : hermes_cli.lifecycle.finalize_session (lifecycle.py:81-97) ;
- post_api_request (B5) : agent.turn_response_intake._fire_post_api_request_hook ;
- post_approval_response (B5) : un vrai refus de tools.approval.check_execute_code_guard ;
  puis le même refus sans personne (cron, -q, webhook), qui n'émet rien (limite de R23).
Imprime une ligne JSON : les plugins chargés et les crochets enregistrés.
"""

from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace


def preparer_state_db() -> None:
    """La state.db du HERMES_HOME temporaire, écrite par le code réel de Hermes
    (hermes_state.py:582 SessionDB ; hermes_state_usage.py:273-297 update_token_counts)."""
    from hermes_constants import get_hermes_home
    from hermes_state import SessionDB

    base = SessionDB(get_hermes_home() / "state.db")
    base.create_session("s-reel", "cli", model="xiaomi/mimo-v2")
    base.update_token_counts(
        "s-reel",
        input_tokens=5000,
        output_tokens=700,
        cache_read_tokens=2000,
        cache_write_tokens=10,
        model="xiaomi/mimo-v2",
        estimated_cost_usd=0.02,
        actual_cost_usd=0.0185,
        absolute=True,
        source="cli",
    )
    base.create_session("c-reel", "subagent", model="z-ai/glm-5.3-flash")
    base.update_token_counts(
        "c-reel",
        input_tokens=900,
        output_tokens=120,
        cache_read_tokens=100,
        model="z-ai/glm-5.3-flash",
        estimated_cost_usd=0.0031,
        absolute=True,
        source="subagent",
    )
    base.close()


def emettre_vrais_refus_hors_terminal(model_tools) -> dict:
    """W2 (R23) : les vrais refus de Hermes hors du terminal, bâtis par son code, sans personne
    et sans modèle, puis émis sans statut comme handle_function_call (model_tools.py:959) :
    - computer_use : `_request_approval` en cron (cron_mode deny par défaut), qui rend
      {"error": "BLOCKED: …", "action": …} (tools/computer_use/tool.py:382-404) ;
    - write_file vers la config SSH : `_check_approval_required_write` en -q
      (tools/file_tools_write_guards.py:359-404), passé à `tool_error` comme write_file
      (tools/file_tools.py:877-884) ;
    - execute_code refusé par le juge sans personne : la vraie porte `_smart_gate`
      (tools/approval.py:764-793) sur un vrai `_smart_verdict` (tools/approval_smart.py:149-171)
      dont seul l'appel au modèle, `_smart_approve`, est remplacé par « deny » (aucun appel de
      modèle) ; le message passe par `_error_result` sans `user_summary`
      (tools/code_execution_tool.py:530-535, 775-777). Le vrai juge émet aussi
      post_approval_response (decided_by aux_llm)."""
    import tools.approval as approbation
    import tools.approval_smart as juge
    from tools.code_execution_tool import _error_result
    from tools.computer_use.tool import _request_approval
    from tools.file_tools_write_guards import _check_approval_required_write
    from tools.registry import tool_error

    resultats: dict[str, str] = {}
    os.environ["HERMES_CRON_SESSION"] = "1"
    try:
        resultats["computer_use"] = _request_approval("click", {})
    finally:
        os.environ.pop("HERMES_CRON_SESSION", None)
    os.environ["HERMES_SINGLE_QUERY_SESSION"] = "1"
    try:
        resultats["write_file"] = tool_error(
            _check_approval_required_write([os.path.expanduser("~/.ssh/config")])
        )
    finally:
        os.environ.pop("HERMES_SINGLE_QUERY_SESSION", None)
    juge._smart_approve = lambda *args, **kwargs: "deny"
    verdict, _ = approbation._smart_gate(
        approbation._EXECUTE_CODE_GATE, "print('CONTENU-CODE')", "CONTENU-DESCRIPTION",
        "execute_code", ["execute_code"], "s-reel", human_present=False,
    )  # fmt: skip
    resultats["execute_code"] = _error_result(verdict["message"])
    for outil, resultat in resultats.items():
        model_tools._emit_post_tool_call_hook(
            function_name=outil,
            function_args={"code": "CONTENU-ARGUMENT"},
            result=resultat,
            session_id="s-reel",
            duration_ms=4,
        )
    return {
        outil: json.loads(r)["error"].startswith("BLOCKED")
        for outil, r in resultats.items()
    }


def emettre_refus_hors_terminal(model_tools) -> None:
    """Des erreurs à la forme des refus hors du terminal, mais sans leur marque (« BLOCKED » en
    tête) : émises sans statut comme handle_function_call (model_tools.py:959), elles restent
    « erreur », sauf le refus d'execute_code qui porte `user_summary` (parade de B5b). Formes
    tirées du code réel :
    `_error_result` de execute_code (tools/code_execution_tool.py:530-535, 775-777),
    `tool_error` de write_file (tools/registry.py:1075-1078 ; tools/file_tools.py:883-884) ;
    computer_use écrit son refus en ligne (tools/computer_use/tool.py:404), recopié ici."""
    from tools.code_execution_tool import _error_result
    from tools.registry import tool_error

    resultats = {
        "execute_code": _error_result(
            "CONTENU-REFUS BLOCKED", user_summary="CONTENU-REFUS-HUMAIN"
        ),
        "computer_use": json.dumps({"error": "CONTENU-REFUS", "action": "click"}),
        "write_file": tool_error("CONTENU-REFUS BLOCKED: write to SSH config"),
    }
    for outil, resultat in resultats.items():
        model_tools._emit_post_tool_call_hook(
            function_name=outil,
            function_args={"code": "CONTENU-ARGUMENT"},
            result=resultat,
            session_id="s-reel",
            duration_ms=5,
        )


def emettre_appel_modele() -> None:
    """B5 : post_api_request par le vrai émetteur (agent/turn_response_intake.py:58-97), dont la
    charge est bâtie par les vraies fabriques de AIAgent (agent/api_request_hooks.py:35-48,
    142-162). Aucun appel de modèle : la réponse est un objet de la forme d'une réponse OpenAI."""
    from agent.api_request_hooks import ApiRequestHooksMixin
    from agent.turn_response_intake import _fire_post_api_request_hook

    class Agent(ApiRequestHooksMixin):
        session_id, platform, model = "s-reel", "cli", "xiaomi/mimo-v2"
        provider, base_url = "openrouter", "https://openrouter.ai/api/v1"
        api_mode, context_compressor, client = "chat_completions", None, None
        _last_api_first_chunk_at = None

    reponse = SimpleNamespace(
        model="xiaomi/mimo-v2-20261001",
        provider="xiaomi",
        usage={
            "prompt_tokens": 3000,
            "completion_tokens": 250,
            "prompt_tokens_details": {"cached_tokens": 1000},
        },
    )
    message = SimpleNamespace(
        role="assistant", content="CONTENU-REPONSE", tool_calls=[], finish_reason="stop"
    )
    _fire_post_api_request_hook(
        Agent(), reponse, message, "stop",
        api_messages=[{"role": "user", "content": "CONTENU-PROMPT"}],
        api_call_count=1, api_duration=1.25, api_start_time=1793170000.0,
        api_request_id="req-1", effective_task_id="", turn_id="turn-1",
    )  # fmt: skip


def emettre_refus_d_approbation() -> None:
    """B5 : un vrai refus d'approbation d'execute_code, par le vrai garde
    (tools/approval.py:1216-1290) jusqu'au panneau de la CLI, qui émet pre_approval_request puis
    post_approval_response avec le choix de la personne (tools/approval.py:906-916). La personne
    est un rappel qui répond « deny » (tools/terminal_tool.set_approval_callback). Contexte :
    CLI interactive (HERMES_INTERACTIVE) en mode « ask » (HERMES_EXEC_ASK), sans passerelle ;
    approvals.mode: manual dans config.yaml, donc aucun juge automatique (aucun modèle)."""
    import os

    from tools.approval import check_execute_code_guard
    from tools.terminal_tool import set_approval_callback

    os.environ["HERMES_INTERACTIVE"] = "1"
    os.environ["HERMES_EXEC_ASK"] = "1"
    set_approval_callback(lambda *args, **kwargs: "deny")
    try:
        verdict = check_execute_code_guard("print('CONTENU-CODE')", env_type="local")
    finally:
        set_approval_callback(None)
        os.environ.pop("HERMES_INTERACTIVE", None)
        os.environ.pop("HERMES_EXEC_ASK", None)
    if verdict.get("approved"):
        raise SystemExit("le refus d'approbation n'a pas eu lieu")


SANS_PERSONNE = {
    # cron : tools/approval_context.py:167-169 ; -q (chaque worker du Tableau) :
    # hermes_cli/cli_single_query.py:488-497 ; plateforme sans personne : approval_context.py:175-186.
    "cron": {"HERMES_CRON_SESSION": "1"},
    "q": {"HERMES_SINGLE_QUERY_SESSION": "1"},
    "webhook": {"HERMES_SESSION_PLATFORM": "webhook"},
}


def _lignes_du_flux() -> int:
    from pathlib import Path

    flux = Path(os.environ["HERMES_HOME"]).parent / "Empire" / "Flux"
    return sum(
        len(f.read_text(encoding="utf-8").splitlines()) for f in flux.glob("*.jsonl")
    )


def _derniere_ligne() -> dict:
    from pathlib import Path

    flux = Path(os.environ["HERMES_HOME"]).parent / "Empire" / "Flux"
    lignes = "".join(
        f.read_text(encoding="utf-8") for f in sorted(flux.glob("*.jsonl"))
    )
    return json.loads(lignes.splitlines()[-1])


def emettre_refus_sans_personne() -> dict:
    """R23 : un vrai refus d'execute_code par le vrai garde, sans personne pour répondre (cron,
    -q, webhook ; modes `deny` par défaut, hermes_cli/config_defaults.py:1695-1697). Le garde
    rend `_denied` sans émettre post_approval_response (tools/approval.py:1247-1253) : aucune
    ligne de cette source. Le résultat de l'outil est bâti comme execute_code le bâtit
    (tools/code_execution_tool.py:773-777), puis émis par le vrai post_tool_call, sans statut
    (model_tools.py:959) : la parade branchée (B5b, flux.crochets._statut_hermes_outil) l'écrit
    « bloque »."""
    import model_tools

    from empire_harnais.flux.appels import refus_sans_personne
    from tools.approval import check_execute_code_guard
    from tools.code_execution_tool import _error_result

    sortie = {}
    for nom, env in SANS_PERSONNE.items():
        avant = _lignes_du_flux()
        os.environ.update(env)
        try:
            garde = check_execute_code_guard("print('CONTENU-CODE')", env_type="local")
        finally:
            for cle in env:
                os.environ.pop(cle, None)
        resultat = _error_result(
            garde.get("message") or "execute_code blocked by approval guard.",
            user_summary=garde.get("user_summary"),
        )
        sortie[nom] = {
            "approuve": garde.get("approved"),
            "lignes_ajoutees": _lignes_du_flux() - avant,
            "parade": refus_sans_personne("execute_code", resultat),
        }
        model_tools._emit_post_tool_call_hook(
            function_name="execute_code",
            function_args={"code": "CONTENU-CODE"},
            result=resultat,
            session_id="s-reel",
            duration_ms=7,
        )
        sortie[nom]["statut_post_tool_call"] = _derniere_ligne()["statut"]
    return sortie


def main(racine: str) -> None:
    sys.path.insert(0, racine)
    preparer_state_db()
    from hermes_cli import plugins

    plugins.discover_plugins()
    gestionnaire = plugins.get_plugin_manager()
    charges = [
        p for p in gestionnaire.list_plugins() if p.get("name") == "empire-observateur"
    ]

    import model_tools

    model_tools._emit_post_tool_call_hook(
        function_name="terminal",
        function_args={"command": "CONTENU-ARGUMENT echo x"},
        result='{"output": "CONTENU-RESULTAT"}',
        session_id="s-reel",
        tool_call_id="call-1",
        turn_id="turn-1",
        duration_ms=12,
    )
    model_tools._emit_post_tool_call_hook(
        function_name="kanban_complete",
        function_args={"summary": "CONTENU-ARGUMENT"},
        result='{"error": "CONTENU-BLOCAGE"}',
        session_id="s-reel",
        status="blocked",
        error_type="plugin_block",
        error_message="CONTENU-BLOCAGE",
    )
    # Refus d'approbation : le résultat vient du vrai `_error_json` (tools/terminal_tool.py:1106),
    # et status=None laisse Hermes tirer le statut du résultat, comme handle_function_call
    # (model_tools.py:959, 689-690). Hermes le livre en "error" ; le flux doit dire "bloque".
    from tools.terminal_tool import _error_json

    model_tools._emit_post_tool_call_hook(
        function_name="terminal",
        function_args={"command": "CONTENU-ARGUMENT rm -rf x"},
        result=_error_json(
            "CONTENU-REFUS BLOCKED: Do NOT retry",
            status="blocked",
            user_summary="CONTENU-REFUS-HUMAIN",
        ),
        session_id="s-reel",
        duration_ms=3,
    )
    emettre_refus_hors_terminal(model_tools)

    from hermes_cli.lifecycle import finalize_session, invoke_hook

    invoke_hook(
        "subagent_start",
        parent_session_id="s-reel",
        parent_turn_id="turn-1",
        parent_subagent_id=None,
        child_session_id="c-reel",
        child_subagent_id="sa-1",
        child_role="leaf",
        child_goal="CONTENU-BUT",
    )
    from tools.delegate_tool_results import _fire_subagent_stop_hooks

    resultat = {
        "task_index": 0,
        "summary": "CONTENU-RESUME",
        "status": "completed",
        "duration_seconds": 1.5,
        "tool_trace": [],
        "_child_role": "leaf",
        "_child_cost_usd": 0.01,
    }
    # Un enfant qui a levé : l'entrée vient du vrai `_fabricated_entry(..., "error", ...)`
    # (tools/delegate_tool.py:421 ; tools/delegate_tool_child_run.py:69-78).
    from tools.delegate_tool_child_run import _fabricated_entry

    echec = _fabricated_entry(
        1, "error", "CONTENU-ERREUR", SimpleNamespace(_delegate_role="leaf"), 0.25
    )
    parent = SimpleNamespace(session_id="s-reel", _current_turn_id="turn-1")
    enfants = {
        0: SimpleNamespace(session_id="c-reel"),
        1: SimpleNamespace(session_id="c-echec"),
    }
    _fire_subagent_stop_hooks([resultat, echec], enfants, parent)
    finalize_session(session_id="s-reel", platform="cli", reason="shutdown")
    emettre_appel_modele()
    emettre_refus_d_approbation()
    sans_personne = emettre_refus_sans_personne()
    vrais_refus = emettre_vrais_refus_hors_terminal(model_tools)

    crochets = {
        nom: len(gestionnaire._hooks.get(nom, []))
        for nom in (
            "post_tool_call",
            "subagent_start",
            "subagent_stop",
            "on_session_finalize",
            "post_api_request",
            "post_approval_response",
            "on_kanban_dispatch_tick",
        )
    }
    print(
        json.dumps(
            {
                "plugins": charges,
                "crochets": crochets,
                "sans_personne": sans_personne,
                "vrais_refus": vrais_refus,
            },
            default=str,
        )
    )


if __name__ == "__main__":
    main(sys.argv[1])
