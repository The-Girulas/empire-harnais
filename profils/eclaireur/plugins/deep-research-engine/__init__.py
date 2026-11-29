"""deep-research-engine plugin — registers research_plan/research_search/research_status/research_synthesize tools.

Methodology synthesized from: dzhng/deep-research (breadth/depth loop),
GPT Researcher (planner prompts), DeerFlow (goal state/blockers), Weizhena
(state-as-artifact, coverage validation), HyperResearch (cite-check, critics),
Orchestra (rigor review), Wayfinder (fog of war). See DESIGN.md.
"""

import json
from pathlib import Path

from . import schemas
from . import engine

RUNS_DIR = Path.home() / "Projets" / "deep-research-engine" / "runs"


def register(ctx):
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    ctx.register_tool(
        name="research_plan",
        toolset="research",
        schema=schemas.RESEARCH_PLAN_SCHEMA,
        handler=lambda params, **kw: _safe(lambda: engine.research_plan(ctx, params)),
    )
    ctx.register_tool(
        name="research_search",
        toolset="research",
        schema=schemas.RESEARCH_SEARCH_SCHEMA,
        handler=lambda params, **kw: _safe(lambda: engine.research_search(ctx, params)),
    )
    ctx.register_tool(
        name="research_status",
        toolset="research",
        schema=schemas.RESEARCH_STATUS_SCHEMA,
        handler=lambda params, **kw: _safe(lambda: engine.research_status(ctx, params)),
    )
    ctx.register_tool(
        name="research_synthesize",
        toolset="research",
        schema=schemas.RESEARCH_SYNTH_SCHEMA,
        handler=lambda params, **kw: _safe(lambda: engine.research_synthesize(ctx, params)),
    )


def _safe(fn):
    """Handler contract: never raise; always return JSON."""
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        return json.dumps({"ok": False, "error": str(e)})
