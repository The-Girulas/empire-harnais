"""Tool schemas — the model-facing descriptions. Be precise: this is what the LLM sees."""

RESEARCH_PLAN_SCHEMA = {
    "name": "research_plan",
    "description": (
        "Create a research plan for a question. Decomposes into sub-questions with explicit "
        "research goals, writes runs/<run-id>/state.yaml, and returns the run id. Use BEFORE "
        "any searching on a non-trivial research task."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The canonical research question, verbatim."},
            "tier": {
                "type": "string",
                "enum": ["light", "full", "dissertation"],
                "description": "light=depth1-2 fast; full=complete pipeline; dissertation=multi-session.",
            },
            "constraints": {
                "type": "string",
                "description": "Optional constraints: time range, language, sources to prefer/avoid.",
            },
        },
        "required": ["query"],
    },
}

RESEARCH_SEARCH_SCHEMA = {
    "name": "research_search",
    "description": (
        "Execute one breadth/depth search pass for open sub-questions of a run. Extracts atomic "
        "learnings (each bound to a citation ledger source) and follow-up questions. Returns per-"
        "subquestion learnings; call repeatedly until research_status says coverage is sufficient."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "run_id": {"type": "string"},
            "subquestion_ids": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Subset to search. Omit = all open sub-questions.",
            },
        },
        "required": ["run_id"],
    },
}

RESEARCH_STATUS_SCHEMA = {
    "name": "research_status",
    "description": (
        "Report a run's state: coverage per sub-question, open contradictions, gaps, learnings "
        "missing sources, budget consumed vs ceiling, and the recommended next action."
    ),
    "parameters": {
        "type": "object",
        "properties": {"run_id": {"type": "string"}},
        "required": ["run_id"],
    },
}

RESEARCH_SYNTH_SCHEMA = {
    "name": "research_synthesize",
    "description": (
        "Generate the final cited report for a run. BLOCKING GATES: fails loudly if coverage is "
        "insufficient, any sourced claim lacks verbatim evidence, or rigor review scores below "
        "the tier threshold. Returns report path + gate results."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "run_id": {"type": "string"},
            "style": {
                "type": "string",
                "enum": ["brief", "report", "dossier"],
                "description": "brief=<1 page; report=structured sections; dossier=exhaustive.",
            },
        },
        "required": ["run_id"],
    },
}
