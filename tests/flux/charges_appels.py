"""Charges des crochets post_api_request et post_approval_response (B5), de la forme exacte que
Hermes v0.22.5 envoie, chaque champ cité dans le code installé (~/.hermes/hermes-agent).

`telemetry_schema_version` est ajouté par le répartiteur (hermes_cli/plugins_dispatch.py:272-273).
Les valeurs CONTENU sont des textes qui ne doivent jamais atteindre le flux.
"""

from __future__ import annotations

from types import SimpleNamespace

SCHEMA = {"telemetry_schema_version": "hermes.observer.v1"}

CONTENU_REPONSE = "CONTENU-REPONSE-p1q2 voici la réponse du modèle"
CONTENU_APPEL = "CONTENU-APPEL-v7w8 write_file notes/secret.md"
CONTENU_COMMANDE = "CONTENU-COMMANDE-r3s4 execute_code <<'PY'\nimport os\nPY"
CONTENU_DESCRIPTION = "CONTENU-DESCRIPTION-t5u6 runs arbitrary local Python"
MARQUEURS = (CONTENU_REPONSE, CONTENU_APPEL, CONTENU_COMMANDE, CONTENU_DESCRIPTION)


def usage(
    *, entree=1200, sortie=340, cache_lu=800, cache_ecrit=0, raisonnement=60
) -> dict:
    """`_usage_summary_for_api_request_hook` (agent/api_request_hooks.py:35-48) : `asdict` de
    CanonicalUsage (agent/usage_pricing.py:66-81) sans `raw_usage`, plus `prompt_tokens`
    (entrée + cache lu + cache écrit) et `total_tokens`. Aucun coût n'y figure."""
    prompt = entree + cache_lu + cache_ecrit
    return {
        "input_tokens": entree,
        "output_tokens": sortie,
        "cache_read_tokens": cache_lu,
        "cache_write_tokens": cache_ecrit,
        "reasoning_tokens": raisonnement,
        "request_count": 1,
        "prompt_tokens": prompt,
        "total_tokens": prompt + sortie,
    }


def message_assistant() -> SimpleNamespace:
    """L'objet `assistant_message` de compatibilité, transmis tel quel (turn_response_intake.py:94)."""
    appel = SimpleNamespace(
        id="call_9",
        type="function",
        function=SimpleNamespace(name="write_file", arguments=CONTENU_APPEL),
    )
    return SimpleNamespace(
        role="assistant",
        content=CONTENU_REPONSE,
        tool_calls=[appel],
        finish_reason="tool_calls",
    )


def post_api_request(
    *, modele="z-ai/glm-5.3-flash", fournisseur="openrouter", avec_usage=True
) -> dict:
    """agent/turn_response_intake.py:67-97 (_fire_post_api_request_hook) ; `response` vient de
    `_api_response_payload_for_hook` (agent/api_request_hooks.py:142-162), qui porte le texte de
    la réponse et les arguments des appels d'outils."""
    resume = usage() if avec_usage else None
    message = message_assistant()
    return {
        "task_id": "",
        "turn_id": "turn-7",
        "api_request_id": "req-0007",
        "session_id": "20261028_140500_ab12cd",
        "platform": "discord",
        "model": modele,
        "provider": fournisseur,
        "base_url": "https://openrouter.ai/api/v1",
        "api_mode": "chat_completions",
        "api_call_count": 3,
        "api_duration": 2.3456,
        "started_at": 1793170000.0,
        "ended_at": 1793170002.3456,
        "first_chunk_at": None,
        "finish_reason": "tool_calls",
        "message_count": 14,
        "response_model": "z-ai/glm-5.3-flash-20261001",
        "response": {
            "model": "z-ai/glm-5.3-flash-20261001",
            "upstream_provider": "z-ai",
            "finish_reason": "tool_calls",
            "assistant_message": {
                "role": "assistant",
                "content": CONTENU_REPONSE,
                "tool_calls": [
                    {"function": {"name": "write_file", "arguments": CONTENU_APPEL}}
                ],
            },
            "usage": resume,
        },
        "usage": resume,
        "context_length": 200000,
        "assistant_message": message,
        "assistant_content_chars": len(CONTENU_REPONSE),
        "assistant_tool_call_count": 1,
        "moa_references": None,
        **SCHEMA,
    }


def post_approval_response(
    *, choice="deny", pattern_key="execute_code", surface="cli", decided_by=None
) -> dict:
    """Le refus d'une approbation au terminal de la CLI : `hook_kwargs` de tools/approval.py:911-912
    (command, description, pattern_key, pattern_keys, session_key, surface), `choice` ajouté à
    la ligne 916, puis `turn_id`, `tool_call_id` et `session_id` posés par `_fire_approval_hook`
    (tools/approval_context.py:66-69). Le juge automatique ajoute `decided_by="aux_llm"`
    (tools/approval_smart.py:169). `pattern_key` vaut "execute_code" pour un script
    (tools/approval.py:1231), "cua:<action>:<mode>" pour computer_use (computer_use/tool.py:393)."""
    charge = {
        "command": CONTENU_COMMANDE,
        "description": CONTENU_DESCRIPTION,
        "pattern_key": pattern_key,
        "pattern_keys": [pattern_key],
        "session_key": "agent:main:discord:dm:4242",
        "surface": surface,
        "choice": choice,
        "turn_id": "turn-7",
        "tool_call_id": "call_0003",
        "session_id": "20261028_140500_ab12cd",
        **SCHEMA,
    }
    if decided_by is not None:
        charge["decided_by"] = decided_by
    return charge


class Poison:
    """Une valeur qui lève à toute lecture : la passer dans une charge prouve qu'elle n'est pas lue."""

    def __getattr__(self, nom):
        raise AssertionError(f"lecture interdite : .{nom}")

    def __getitem__(self, cle):
        raise AssertionError(f"lecture interdite : [{cle!r}]")

    def __iter__(self):
        raise AssertionError("lecture interdite : itération")

    def __str__(self):
        raise AssertionError("lecture interdite : str()")

    __repr__ = __str__

    def __len__(self):
        raise AssertionError("lecture interdite : len()")

    def __eq__(self, autre):
        raise AssertionError("lecture interdite : ==")

    __hash__ = None
