"""Charges utiles des crochets, de la forme exacte que Hermes v0.22.5 envoie.

Chaque fabrique reproduit un appel réel du code installé (~/.hermes/hermes-agent, tag v0.22.5),
cité ligne à ligne. `telemetry_schema_version` est ajouté par le répartiteur à chaque crochet
(hermes_cli/plugins_dispatch.py:273 ; hermes_cli/middleware.py:16).

Les valeurs marquées CONTENU sont des textes qui ne doivent jamais atteindre le flux.
"""

from __future__ import annotations

import json

SCHEMA = {"telemetry_schema_version": "hermes.observer.v1"}

CONTENU_ARGUMENT = "CONTENU-ARGUMENT-a1b2 echo bonjour > /tmp/x"
CONTENU_RESULTAT = "CONTENU-RESULTAT-c3d4"
CONTENU_BLOCAGE = "CONTENU-BLOCAGE-e5f6 carte sans artefact"
CONTENU_BUT = "CONTENU-BUT-g7h8 rédige la note"
CONTENU_RESUME = "CONTENU-RESUME-i9j0 voici le travail"
CONTENU_REFUS = "CONTENU-REFUS-k1l2 BLOCKED: rm -rf flagged. Do NOT retry"
CONTENU_REFUS_HUMAIN = "CONTENU-REFUSH-m3n4 Commande refusée par le Monarque"
MARQUEURS = (
    CONTENU_ARGUMENT,
    CONTENU_RESULTAT,
    CONTENU_BLOCAGE,
    CONTENU_BUT,
    CONTENU_RESUME,
    CONTENU_REFUS,
    CONTENU_REFUS_HUMAIN,
)


def post_tool_call(*, status="ok", duration_ms=42, tool_name="terminal") -> dict:
    """model_tools.py:691-696 (_emit_post_tool_call_hook), identités de _CallIds.hook_kwargs
    (model_tools.py:643-653 : None devient "")."""
    return {
        "tool_name": tool_name,
        "args": {"command": CONTENU_ARGUMENT},
        "result": '{"output": "' + CONTENU_RESULTAT + '"}',
        "task_id": "",
        "session_id": "20261028_140500_ab12cd",
        "tool_call_id": "call_0001",
        "turn_id": "turn-7",
        "api_request_id": "",
        "duration_ms": duration_ms,
        "status": status,
        "error_type": None,
        "error_message": None,
        "middleware_trace": [],
        **SCHEMA,
    }


def post_tool_call_bloque() -> dict:
    """Chemin bloqué : model_tools.py:941-944 rend `_emit(result, status="blocked", error_type,
    error_message)` ; `_pre_dispatch_guards` donne ("plugin_block", message) (model_tools.py:788) ;
    duration_ms vaut alors sa valeur par défaut 0 (model_tools.py:677)."""
    charge = post_tool_call(
        status="blocked", duration_ms=0, tool_name="kanban_complete"
    )
    charge.update(
        {
            "result": '{"error": "' + CONTENU_BLOCAGE + '"}',
            "error_type": "plugin_block",
            "error_message": CONTENU_BLOCAGE,
        }
    )
    return charge


def resultat_refus_approbation() -> str:
    """Le résultat de l'outil terminal quand l'approbation refuse la commande :
    `_error_json(message, status="blocked", user_summary=...)` (tools/terminal_tool.py:1106,
    message tiré de 1101-1105),
    soit {"output": "", "exit_code": -1, "error": ..., "status": "blocked", ...}
    (tools/terminal_tool.py:1033-1039), rendu tel quel par terminal_tool (1557-1558)."""
    corps = {
        "output": "",
        "exit_code": -1,
        "error": CONTENU_REFUS,
        "status": "blocked",
        "user_summary": CONTENU_REFUS_HUMAIN,
    }
    return json.dumps(corps, ensure_ascii=False)


def post_tool_call_refus_approbation() -> dict:
    """Un appel que l'approbation de Hermes refuse. handle_function_call émet sans statut
    (`_emit(result, duration_ms=...)`, model_tools.py:959) ; `_emit_post_tool_call_hook` tire
    alors le statut du résultat (model_tools.py:689-690) par `_tool_result_observer_fields`,
    qui rend ("error", "tool_error", error) dès que le JSON porte une clé `error`
    (model_tools.py:656-661). Le refus arrive donc avec status="error"."""
    charge = post_tool_call(status="error", duration_ms=3, tool_name="terminal")
    charge.update(
        {
            "result": resultat_refus_approbation(),
            "error_type": "tool_error",
            "error_message": CONTENU_REFUS,
        }
    )
    return charge


def resultat_refus_execute_code(*, avec_resume: bool) -> str:
    """Le résultat de execute_code quand l'approbation refuse le script :
    `_error_result(message, user_summary=...)` (tools/code_execution_tool.py:775-777), soit
    {"status": "error", "error": ..., "tool_calls_made": 0, "duration_seconds": 0}
    (code_execution_tool.py:530-535). `user_summary` n'y est que si le garde en donne un :
    oui pour `_denied` (tools/approval.py:541-547), non pour le refus du juge automatique sans
    humain (approval.py:786-793) ni pour l'approbation en attente (approval.py:567-600)."""
    corps = {
        "status": "error",
        "error": CONTENU_REFUS,
        "tool_calls_made": 0,
        "duration_seconds": 0,
    }
    if avec_resume:
        corps["user_summary"] = CONTENU_REFUS_HUMAIN
    return json.dumps(corps, ensure_ascii=False)


def resultat_refus_computer_use() -> str:
    """Le résultat de computer_use quand l'approbation refuse l'action :
    `json.dumps({"error": message, "action": action})` (tools/computer_use/tool.py:404),
    pour une action destructive soumise au garde (tool.py:338-342)."""
    return json.dumps({"error": CONTENU_REFUS, "action": "click"})


def resultat_refus_ecriture() -> str:
    """Le résultat de write_file quand l'approbation refuse d'écrire la config SSH : le message
    de tools/file_tools_write_guards.py:389-404, passé à `tool_error` (tools/file_tools.py:877,
    883-884), qui rend {"error": message} (tools/registry.py:1075-1078)."""
    return json.dumps({"error": CONTENU_REFUS}, ensure_ascii=False)


def post_tool_call_refus_hors_terminal(outil: str, resultat: str) -> dict:
    """Un refus d'approbation hors du terminal, émis comme le refus du terminal : sans statut
    (model_tools.py:959), donc tiré du résultat en "error" par sa clé `error`
    (model_tools.py:656-661, 689-690)."""
    charge = post_tool_call(status="error", duration_ms=5, tool_name=outil)
    charge.update(
        {
            "result": resultat,
            "error_type": "tool_error",
            "error_message": CONTENU_REFUS,
        }
    )
    return charge


def subagent_start() -> dict:
    """tools/delegate_tool.py:352-359."""
    return {
        "parent_session_id": "20261028_140500_ab12cd",
        "parent_turn_id": "turn-7",
        "parent_subagent_id": None,
        "child_session_id": "20261028_140600_ef34gh",
        "child_subagent_id": "sa-3f2e",
        "child_role": "leaf",
        "child_goal": CONTENU_BUT,
        **SCHEMA,
    }


def subagent_stop(
    *, child_status="completed", child_session_id="20261028_140600_ef34gh"
) -> dict:
    """tools/delegate_tool_results.py:380-389 ; l'historique d'outils a la forme de
    _subagent_stop_tool_call_history (delegate_tool_results.py:139-163)."""
    return {
        "parent_session_id": "20261028_140500_ab12cd",
        "parent_turn_id": "turn-7",
        "child_session_id": child_session_id,
        "child_role": "leaf",
        "child_summary": CONTENU_RESUME,
        "child_status": child_status,
        "tool_call_history": [
            {
                "tool_name": "write_file",
                "tool_input": {
                    "argument_keys": ["content", "path"],
                    "targets": {"path": "notes/x.md"},
                },
                "input_bytes": 128,
                "output_bytes": 32,
                "status": "ok",
            }
        ],
        "duration_ms": 61234,
        **SCHEMA,
    }


def on_session_finalize(
    *, session_id="20261028_140500_ab12cd", reason="shutdown"
) -> dict:
    """hermes_cli/lifecycle.py:81-97, appelé par gateway/run_shutdown_session_end.py:66-68
    (session_id, platform, reason) ; la passerelle passe platform="gateway" à l'arrêt
    (gateway/run_shutdown.py:1178-1180)."""
    return {"session_id": session_id, "platform": "gateway", "reason": reason, **SCHEMA}
