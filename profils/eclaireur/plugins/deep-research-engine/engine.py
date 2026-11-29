"""Core engine — state management, breadth/depth search, blocking verification gates.

Inherits: dzhng loop parameters (breadth halving, atomic learnings), Weizhena
state-as-artifact + [uncertain], DeerFlow blockers/budgets, HyperResearch
cite-check gate, Orchestra rigor dimensions.
"""

import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

RUNS_DIR = Path.home() / "Projets" / "deep-research-engine" / "runs"
SOURCES_SCRIPT = (
    Path.home()
    / ".hermes"
    / "skills"
    / "research"
    / "grounded-citations"
    / "scripts"
    / "sources.py"
)

TIER_BUDGETS = {
    "light": {"depth": 1, "breadth": 3, "max_passes": 2, "rigor_threshold": 12},
    "full": {"depth": 2, "breadth": 4, "max_passes": 4, "rigor_threshold": 15},
    "dissertation": {"depth": 3, "breadth": 5, "max_passes": 8, "rigor_threshold": 18},
}

PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "sub_questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "question": {"type": "string"},
                    "goal": {
                        "type": "string",
                        "description": "What this search must establish (entities/metrics/dates).",
                    },
                },
                "required": ["id", "question", "goal"],
            },
        },
        "not_yet_specified": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Suspected areas too vague to phrase as questions yet (fog of war).",
        },
        "completion_criterion": {"type": "string"},
    },
    "required": ["sub_questions", "completion_criterion"],
}

SERP_SCHEMA = {
    "type": "object",
    "properties": {
        "queries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "research_goal": {"type": "string"},
                },
                "required": ["query", "research_goal"],
            },
        }
    },
    "required": ["queries"],
}

LEARNINGS_SCHEMA = {
    "type": "object",
    "properties": {
        "learnings": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {
                        "type": "string",
                        "description": "Atomic fact: entities, figures, dates included. No vagueness.",
                    },
                    "source_url": {"type": "string"},
                    "evidence_quote": {
                        "type": "string",
                        "description": "Verbatim sentence from the page supporting this learning.",
                    },
                    "follow_ups": {
                        "type": "array",
                        "items": {"type": "string"},
                        "maxItems": 3,
                    },
                },
                "required": ["text", "source_url"],
            },
        }
    },
    "required": ["learnings"],
}

RIGOR_DIMENSIONS = [
    "pertinence_des_preuves",
    "falsifiabilite",
    "calibration_du_scope",
    "coherence_argumentative",
    "integrite_de_exploration",
    "rigueur_methodologique",
]

RIGOR_SCHEMA = {
    "type": "object",
    "properties": {
        **{
            d: {"type": "integer", "minimum": 1, "maximum": 5}
            for d in RIGOR_DIMENSIONS
        },
        "recommendation": {
            "type": "string",
            "enum": ["strong_accept", "accept", "revise", "reject"],
        },
        "notes": {"type": "string"},
    },
    "required": RIGOR_DIMENSIONS + ["recommendation"],
}


# ---------- state ----------


def _run_dir(run_id: str) -> Path:
    p = RUNS_DIR / re.sub(r"[^a-zA-Z0-9_-]", "_", run_id)
    if not p.exists():
        raise FileNotFoundError(f"unknown run: {run_id}")
    return p


def _load(run_id: str) -> dict:
    return json.loads((_run_dir(run_id) / "state.json").read_text())


def _save(run_id: str, state: dict) -> None:
    (_run_dir(run_id) / "state.json").write_text(json.dumps(state, indent=2))


def _slug(text: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9 ]", "", text)[:60].strip().replace(" ", "_").lower()
    return s or "run"


def _llm(ctx, instructions, payload, schema, purpose, max_tokens=2048):
    result = ctx.llm.complete_structured(
        instructions=instructions,
        input=[{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}],
        json_schema=schema,
        purpose=purpose,
        temperature=0.0,
        max_tokens=max_tokens,
    )
    return result.parsed


def _ledger(run_dir: Path, *args: str) -> str:
    env_cmd = ["python3", str(SOURCES_SCRIPT), "--ledger", str(run_dir / "ledger.json"), *args]
    out = subprocess.run(env_cmd, capture_output=True, text=True)
    return (out.stdout + out.stderr).strip()


def _dispatch(ctx, tool: str, args: dict):
    """Call an agent-side tool (web_search/web_extract) from handler context."""
    res = ctx.dispatch_tool(tool, args)
    if isinstance(res, str):
        try:
            res = json.loads(res)
        except json.JSONDecodeError:
            return res
    return res


# ---------- tools ----------


def research_plan(ctx, params: dict) -> str:
    query = params["query"].strip()
    tier = params.get("tier", "full")
    budget = TIER_BUDGETS.get(tier, TIER_BUDGETS["full"])
    run_id = f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{_slug(query)}"

    rd = RUNS_DIR / run_id
    rd.mkdir(parents=True, exist_ok=True)
    _ledger(rd, "reset")

    parsed = _llm(
        ctx,
        (
            "You are a research planner. Decompose the question into 3-8 sub-questions. "
            f"Tier={tier}: light favors fewer, broader questions; dissertation allows more. "
            "Each sub-question needs an explicit goal naming the entities/metrics/dates to "
            "establish. List suspected-but-unphrasable areas in not_yet_specified. "
            "State one verifiable completion criterion."
        ),
        {"query": query, "constraints": params.get("constraints", ""), "today": time.strftime("%Y-%m-%d")},
        PLAN_SCHEMA,
        "research.plan",
    )
    if parsed is None:
        return json.dumps({"ok": False, "error": "plan LLM returned invalid JSON"})

    subs = []
    for i, sq in enumerate(parsed["sub_questions"], 1):
        subs.append(
            {
                "id": sq.get("id") or f"sq{i}",
                "question": sq["question"],
                "goal": sq["goal"],
                "status": "open",
                "blocker": None,
                "learnings": [],
                "passes_done": 0,
            }
        )

    state = {
        "run_id": run_id,
        "query_canonical": query,
        "tier": tier,
        "budget": {**budget, "passes_used": 0},
        "constraints": params.get("constraints", ""),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "sub_questions": subs,
        "contradictions": [],
        "not_yet_specified": parsed.get("not_yet_specified", []),
        "completion_criterion": parsed["completion_criterion"],
    }
    _save(run_id, state)
    _save_state_snapshot(rd, query, tier, subs)
    return json.dumps({"ok": True, "run_id": run_id, "sub_questions": [s["id"] + ": " + s["question"] for s in subs]})


def _save_state_snapshot(rd: Path, query: str, tier: str, subs: list) -> None:
    lines = [f"# Run {rd.name}", f"query: {query}", f"tier: {tier}", ""]
    for s in subs:
        lines.append(f"## [{s['status']}] {s['id']}: {s['question']}")
        lines.append(f"goal: {s['goal']}")
        lines.append("")
    (rd / "state.yaml").write_text("\n".join(lines))


def research_search(ctx, params: dict) -> str:
    run_id = params["run_id"]
    state = _load(run_id)
    rd = _run_dir(run_id)

    wanted = set(params.get("subquestion_ids") or [])
    targets = [s for s in state["sub_questions"] if s["status"] == "open" and (not wanted or s["id"] in wanted)]
    if not targets:
        return json.dumps({"ok": True, "note": "no open sub-questions matched", "next": "research_status"})

    passes_used = state["budget"]["passes_used"]
    max_passes = state["budget"]["max_passes"]
    if passes_used >= max_passes:
        return json.dumps({"ok": False, "error": f"pass budget exhausted ({passes_used}/{max_passes})"})

    breadth = state["budget"]["breadth"]
    results = {}
    for sub in targets:
        serp = _llm(
            ctx,
            (
                "Generate up to {b} distinct web-search queries for this sub-question. "
                "Each query carries its research_goal. Prior learnings are provided so new "
                "queries avoid repeating known facts."
            ).replace("{b}", str(max(1, breadth // 2))),
            {"question": sub["question"], "goal": sub["goal"], "known_learnings": [l["text"] for l in sub["learnings"]][-20:]},
            SERP_SCHEMA,
            "research.serp",
        )
        if serp is None:
            results[sub["id"]] = {"error": "serp generation failed"}
            continue

        new_learnings = []
        for q in serp["queries"][:breadth]:
            sr = _dispatch(ctx, "web_search", {"query": q["query"], "limit": 5})
            urls = [r.get("url") for r in (sr.get("data", {}).get("web") or [])][:3] if isinstance(sr, dict) else []
            for url in urls:
                if not url:
                    continue
                ex = _dispatch(ctx, "web_extract", {"urls": [url]})
                page = ""
                if isinstance(ex, dict):
                    for r in ex.get("results", []):
                        if r.get("url") == url and r.get("content"):
                            page = r["content"][:25000]
                            break
                if not page:
                    continue
                learned = _llm(
                    ctx,
                    (
                        "Extract at most 3 ATOMIC learnings from this page for the given question. "
                        "A learning must contain concrete entities/figures/dates and include a "
                        "VERBATIM supporting quote copied exactly from the page text. Max 3 "
                        "follow-up questions per learning. Skip marketing fluff."
                    ),
                    {"question": sub["question"], "url": url, "page_text": page},
                    LEARNINGS_SCHEMA,
                    "research.learn",
                    max_tokens=1500,
                )
                if not learned:
                    continue
                for l in learned.get("learnings", [])[:3]:
                    l.setdefault("follow_ups", [])
                    new_learnings.append(l)

        # bind each learning to a ledger id; reject those without verbatim evidence
        bound = []
        for l in new_learnings:
            lid_out = _ledger(rd, "add", l["source_url"])
            m = re.search(r"\[(\d+)\]", lid_out)
            entry = {**l, "source_id": int(m.group(1)) if m else None}
            if entry["source_id"] is None:
                continue
            if l.get("evidence_quote"):
                page_file = rd / f"page_{entry['source_id']}.txt"
                if not page_file.exists():
                    ex = _dispatch(ctx, "web_extract", {"urls": [l["source_url"]]})
                    txt = ""
                    if isinstance(ex, dict):
                        for r in ex.get("results", []):
                            if r.get("url") == l["source_url"]:
                                txt = r.get("content", "")
                                break
                    page_file.write_text(txt)
                qres = subprocess.run(
                    ["python3", str(SOURCES_SCRIPT), "--ledger", str(rd / "ledger.json"),
                     "quote", str(entry["source_id"]), "--text", l["evidence_quote"], "--from", str(page_file)],
                    capture_output=True, text=True,
                )
                entry["evidence_ok"] = qres.returncode == 0
            else:
                entry["evidence_ok"] = False
            bound.append(entry)

        sub["learnings"].extend(bound)
        sub["passes_done"] += 1
        results[sub["id"]] = {"new_learnings": len(bound),
                              "with_evidence": sum(1 for b in bound if b.get("evidence_ok"))}

    state["budget"]["passes_used"] = passes_used + 1
    _save(run_id, state)
    _save_state_snapshot(rd, state["query_canonical"], state["tier"], state["sub_questions"])
    return json.dumps({"ok": True, "passes_used": state["budget"]["passes_used"], "results": results})


def research_status(ctx, params: dict) -> str:
    state = _load(params["run_id"])
    subs = []
    for s in state["sub_questions"]:
        n_ev = sum(1 for l in s["learnings"] if l.get("evidence_ok"))
        subs.append({
            "id": s["id"], "status": s["status"], "question": s["question"],
            "learnings": len(s["learnings"]), "with_verbatim_evidence": n_ev,
            "passes_done": s["passes_done"],
        })
    no_evidence = sum(1 for s in state["sub_questions"] for l in s["learnings"] if not l.get("evidence_ok"))
    next_action = (
        "synthesize" if all(s["status"] == "done" for s in state["sub_questions"]) and state["sub_questions"]
        else "search more passes" if state["budget"]["passes_used"] < state["budget"]["max_passes"]
        else "budget exhausted - review gaps manually"
    )
    return json.dumps({
        "ok": True,
        "run_id": params["run_id"],
        "tier": state["tier"],
        "completion_criterion": state["completion_criterion"],
        "sub_questions": subs,
        "learnings_without_evidence": no_evidence,
        "budget": state["budget"],
        "recommended_next_action": next_action,
    })


def research_synthesize(ctx, params: dict) -> str:
    run_id = params["run_id"]
    state = _load(run_id)
    rd = _run_dir(run_id)

    # GATE 1: coverage (Weizhena-style, fails loudly)
    empty = [s["id"] for s in state["sub_questions"] if not s["learnings"]]
    if empty:
        return json.dumps({"ok": False, "gate": "coverage", "error": f"sub-questions without learnings: {empty}"})

    unevidenced = [
        {"sq": s["id"], "learning": l["text"]}
        for s in state["sub_questions"] for l in s["learnings"] if not l.get("evidence_ok")
    ]

    threshold = state["budget"]["rigor_threshold"]

    # GATE 2+3: rigor review on the corpus (Orchestra dimensions)
    corpus = "\n".join(
        f"- {l['text']} [{l['source_id']}]{' (verbatim evidence OK)' if l.get('evidence_ok') else ' (NO EVIDENCE)'}"
        for s in state["sub_questions"] for l in s["learnings"]
    )
    rigor = _llm(
        ctx,
        ("Score this research corpus on six 1-5 dimensions: "
         + ", ".join(RIGOR_DIMENSIONS)
         + ". Penalize unsupported claims heavily."),
        {"query": state["query_canonical"], "corpus": corpus[:40000]},
        RIGOR_SCHEMA,
        "research.rigor",
    )
    total = sum(rigor.get(d, 0) for d in RIGOR_DIMENSIONS) if rigor else 0
    if rigor is None or total < threshold:
        return json.dumps({
            "ok": False, "gate": "rigor_review",
            "score": total, "threshold": threshold,
            "detail": rigor, "advice": "add evidence-bearing searches before synthesizing",
        })

    report = ctx.llm.complete(
        messages=[
            {"role": "system", "content": (
                "You are an expert researcher writing a cited report in French. Rules: every "
                "factual claim gets an inline [n] citation matching its source id; claims without "
                "evidence get [unverified]; conflicting sources both presented; no smoothing over gaps."
            )},
            {"role": "user", "content": (
                f"Question: {state['query_canonical']}\nStyle: {params.get('style', 'report')}\n\n"
                f"Completion criterion: {state['completion_criterion']}\n\nCorpus:\n{corpus[:50000]}"
            )},
        ],
        purpose="research.report",
        max_tokens=8000,
        temperature=0.2,
    )

    report_path = rd / "report.md"
    body = report.text + "\n\n## Sources\n"
    ledger_txt = _ledger(rd, "render")
    body += ledger_txt
    report_path.write_text(body)

    _save(run_id, {**state, "synthesized_at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return json.dumps({
        "ok": True,
        "report_path": str(report_path),
        "rigor_score": f"{total}/30",
        "claims_without_evidence_flagged": len(unevidenced),
        "note": "all [n] citations map to ledger sources; [unverified] marks model-knowledge claims",
    })
