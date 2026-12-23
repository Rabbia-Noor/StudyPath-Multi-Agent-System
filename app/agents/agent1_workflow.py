"""Agent 1 — University Research & Recommendation (LangGraph).

Graph
-----
    START
      │
    load_context            normalise profile + preferences, seed run
      │
    parse_intent            deterministic prompt parsing + conflict detection
      │
    live_research           optional live web research for missing countries
      │
    research                MCP: catalog_search  (wide recall)
      │
    gather_requirements     MCP: program_bundles (requirements, scholarships, sources)
      │
    evaluate_and_rank       MCP: score_programs  (eligibility + budget + score)
      │
    explain                 optional LLM polish, template fallback, hard timeout
      │
    persist                 MCP: persist_recommendations (frozen snapshots)
      │
    finalize                metrics, notes, END
"""
from __future__ import annotations

import asyncio
import json as _json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph
from app.config import settings
from app.domain import intent as intent_mod
from app.mcp_server.client import call_tool
from app.schemas import StudyPathState
from app.services.llm import llm

log = logging.getLogger("studypath.agent1")

_MAX_LLM_ITEMS = 6
_LLM_SYSTEM = (
    "You are an academic advisor. Rewrite study-abroad recommendation explanations. "
    "Use ONLY the facts provided — never invent fees, deadlines, rankings or requirements. "
    "Be concise: 2-3 sentences per programme, second person, no marketing language. "
    "Return JSON: {\"items\": [{\"program_id\": \"...\", \"explanation\": \"...\"}]}"
)

_COUNTRY_ALIASES = {
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "great britain": "United Kingdom",
    "britain": "United Kingdom",
    "england": "United Kingdom",
    "united kingdom": "United Kingdom",
}


def _norm_countries(countries: list[str] | None) -> list[str]:
    out: list[str] = []
    for c in countries or []:
        key = str(c or "").strip().lower()
        if not key:
            continue
        val = _COUNTRY_ALIASES.get(key, str(c).strip())
        if val.lower() not in {x.lower() for x in out}:
            out.append(val)
    return out


def _stamp(state: StudyPathState, node: str, started: float, detail: dict | None = None) -> None:
    ms = int((time.perf_counter() - started) * 1000)
    state.setdefault("trace", []).append({
        "node": node, "ms": ms, "at": datetime.now(timezone.utc).isoformat(),
        **(detail or {}),
    })


# --------------------------------------------------------------------------- nodes
async def load_context(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    profile = dict(state.get("student_profile") or {})
    prefs = dict(state.get("preferences") or {})
    profile.setdefault("cgpa_scale", 4.0)

    state["student_profile"] = profile
    state["preferences"] = prefs
    state.setdefault("run_id", uuid.uuid4().hex)
    state.setdefault("trace", [])
    state.setdefault("notes", [])
    _stamp(state, "load_context", started)
    return state


async def parse_intent(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    text = state.get("custom_instructions") or ""
    if not text.strip():
        text = (state.get("student_profile") or {}).get("custom_instructions") or ""

    result = await call_tool(
        "agent1", "parse_student_intent",
        text=text, profile=state.get("student_profile") or {},
        preferences=state.get("preferences") or {},
    )
    intent = result.get("intent", {}) if isinstance(result, dict) else {}
    conflicts = result.get("conflicts", []) if isinstance(result, dict) else []
    clarifications = result.get("clarifications", []) if isinstance(result, dict) else []

    overrides = state.get("overrides") or {}
    effective = intent_mod.merge_preferences(state.get("preferences") or {}, intent, overrides)
    if effective.get("preferred_countries"):
        effective["preferred_countries"] = _norm_countries(effective["preferred_countries"])

    state["parsed_intent"] = {**intent, "raw_text": text}
    state["notes"] = (state.get("notes") or []) + clarifications
    if conflicts:
        state["notes"].append(
            f"{len(conflicts)} conflict(s) between your saved profile and your instructions were detected; "
            "the instructions took precedence for this search."
        )
    state["notes"].append(
        "Effective search: countries=%s, degree=%s, field=%s, budget=%s %s." % (
            ", ".join(effective.get("preferred_countries") or []) or "any",
            effective.get("desired_degree") or "any",
            effective.get("desired_field") or "any",
            effective.get("currency"), f"{effective.get('tuition_budget_annual'):,.0f}"
            if effective.get("tuition_budget_annual") else "not set",
        )
    )
    state["parsed_intent"]["effective_preferences"] = effective
    state["parsed_intent"]["conflicts"] = conflicts
    _stamp(state, "parse_intent", started, {"conflicts": len(conflicts)})
    return state


_DEGREE_WORDS = {"Masters": "Master's", "Doctoral": "PhD", "Bachelors": "Bachelor's"}


async def live_research(state: StudyPathState) -> StudyPathState:
    """Member 2 hook (live mode only): fetch official pages for countries missing from the catalog."""
    started = time.perf_counter()
    if settings.research_mode != "live":
        _stamp(state, "live_research", started, {"skipped": "catalog mode"})
        return state

    eff = (state.get("parsed_intent") or {}).get("effective_preferences") or {}
    countries = _norm_countries(eff.get("preferred_countries"))
    field = eff.get("desired_field")
    if not countries or not field:
        _stamp(state, "live_research", started, {"skipped": "no country or field"})
        return state

    saved = 0
    try:
        from app.services import catalog as catalog_svc
        from app.services.web_research import research_country

        programs = await asyncio.to_thread(catalog_svc.list_programs)
        have = {
            _norm_countries([p.get("country")])[0].lower()
            for p in programs
            if p.get("country")
        }
        missing = [c for c in countries if c.lower() not in have]
        degree = _DEGREE_WORDS.get(eff.get("desired_degree") or "", "Master's")
        for country in missing:
            res = await asyncio.to_thread(research_country, country, field, degree, 3)
            results = res.get("results", []) if isinstance(res, dict) else []
            n = sum(1 for r in results if r.get("status") == "saved")
            saved += n
            state.setdefault("notes", []).append(
                f"{country}: no catalog data, searched the web and added {n} draft programme(s) "
                "marked 'needs verification'." if res.get("ok") else
                f"{country}: web search failed ({res.get('error')})."
            )
            skipped = [
                f"{r.get('university_id') or r.get('url')}: {r.get('error')}"
                for r in results
                if r.get("status") != "saved" and r.get("error")
            ]
            if skipped:
                state.setdefault("notes", []).append(
                    f"{country} skipped items: " + "; ".join(skipped[:3])
                )
    except Exception as exc:  # noqa: BLE001
        log.warning("live_research failed: %s", exc, exc_info=True)
        state.setdefault("notes", []).append(f"Live web research failed ({exc}); used the catalog only.")
    _stamp(state, "live_research", started, {"saved": saved})
    return state


async def research(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    eff = (state.get("parsed_intent") or {}).get("effective_preferences") or {}
    countries = _norm_countries(eff.get("preferred_countries")) or None
    result = await call_tool(
        "agent1", "catalog_search",
        countries=countries,
        degree_level=eff.get("desired_degree") or None,
        field=eff.get("desired_field") or None,
        max_tuition=eff.get("tuition_budget_annual"),
        currency=eff.get("currency") or "EUR",
        intake=eff.get("preferred_intake"),
        study_mode=eff.get("study_mode"),
        limit=100,
    )
    candidates = result.get("programs", []) if isinstance(result, dict) else []
    state["candidate_programs"] = candidates
    if not candidates:
        state.setdefault("notes", []).append(
            "No programmes matched your filters. Try widening the country list, degree level or budget."
        )
    _stamp(state, "research", started, {"candidates": len(candidates)})
    return state


async def gather_requirements(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    ids = [p["id"] for p in state.get("candidate_programs") or []]
    if not ids:
        state["requirement_sets"] = {}
        _stamp(state, "gather_requirements", started, {"programs": 0})
        return state

    result = await call_tool("agent1", "program_bundles", program_ids=ids)
    bundles = result.get("bundles", {}) if isinstance(result, dict) else {}
    state["requirement_sets"] = {
        pid: b.get("requirements", []) for pid, b in bundles.items()
    }
    state["program_bundles"] = bundles
    _stamp(state, "gather_requirements", started, {"programs": len(bundles)})
    return state


async def evaluate_and_rank(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    ids = [p["id"] for p in state.get("candidate_programs") or []]
    if not ids:
        state["eligibility_results"] = []
        state["recommendations"] = []
        _stamp(state, "evaluate_and_rank", started, {"scored": 0})
        return state

    eff = (state.get("parsed_intent") or {}).get("effective_preferences") or {}
    result = await call_tool(
        "agent1", "score_programs",
        profile=state.get("student_profile") or {},
        preferences=eff,
        parsed_intent=state.get("parsed_intent") or {},
        program_ids=ids,
    )
    scored = result.get("results", []) if isinstance(result, dict) else []
    state["eligibility_results"] = scored

    bundles = state.get("program_bundles") or {}
    recommend: list[dict[str, Any]] = []
    for item in scored:
        bundle = bundles.get(item["program_id"], {})
        program = bundle.get("program", {})
        recommend.append({
            **item,
            "program": program,
            "requirements": bundle.get("requirements", []),
            "scholarships": bundle.get("scholarships", []),
            "sources": bundle.get("sources", []),
            "explanation_source": "template",
        })
    state["recommendations"] = recommend
    _stamp(state, "evaluate_and_rank", started, {"scored": len(scored)})
    return state


async def explain(state: StudyPathState) -> StudyPathState:
    """Optional LLM polish. Deterministic template content is always already present."""
    started = time.perf_counter()
    recs = state.get("recommendations") or []
    use_llm = state.get("use_llm")
    llm_used = False

    if recs and llm.available and use_llm is not False:
        shown = [r for r in recs if r["bucket"] != "excluded"][:_MAX_LLM_ITEMS]
        payload = [
            {
                "program_id": r["program_id"],
                "programme": f"{r['program'].get('name')} — {r['program'].get('university_name')}",
                "country": r["program"].get("country"),
                "eligibility": r["eligibility"],
                "score": r["score"],
                "bucket": r["bucket"],
                "facts": r.get("reasons", [])[:6],
            }
            for r in shown
        ]
        text = await llm.complete(
            _LLM_SYSTEM, _json.dumps(payload, indent=1), temperature=0.3, max_tokens=900,
        )
        data = None
        if text:
            from app.services.llm import extract_json
            data = extract_json(text)
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            by_id = {
                i.get("program_id"): i.get("explanation")
                for i in data["items"] if isinstance(i, dict)
            }
            for r in recs:
                new_text = by_id.get(r["program_id"])
                if new_text and isinstance(new_text, str) and 20 < len(new_text) < 900:
                    r["explanation"] = new_text.strip()
                    r["explanation_source"] = "llm"
                    llm_used = True
    state["llm_used"] = llm_used
    _stamp(state, "explain", started, {"llm_used": llm_used})
    return state


async def persist(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    recs = state.get("recommendations") or []
    if not recs:
        _stamp(state, "persist", started, {"saved": 0})
        return state

    limit = int(state.get("limit") or 12)
    include_not_eligible = bool((state.get("overrides") or {}).get("include_not_eligible"))
    visible = [r for r in recs if r["bucket"] != "excluded" or include_not_eligible][:limit]

    items = [
        {
            "program_id": r["program_id"], "eligibility": r["eligibility"], "bucket": r["bucket"],
            "score": r["score"], "score_breakdown": r["score_breakdown"], "checks": r["checks"],
            "reasons": ([r["explanation"]] if r.get("explanation") else r["reasons"]),
            "missing_info": r.get("missing_info") or [],
            "estimated_annual_cost": r.get("estimated_annual_cost"),
            "cost_currency": r.get("cost_currency"),
            "scholarship_matches": r.get("scholarship_matches") or r.get("scholarships") or [],
            "explanation_source": r.get("explanation_source", "template"),
        }
        for r in visible
    ]
    result = await call_tool(
        "agent1", "persist_recommendations",
        user_id=state["user_id"], run_id=state["run_id"], items=items,
        profile_snapshot=state.get("student_profile") or {},
        prompt=state.get("custom_instructions"),
    )
    state["recommendations"] = visible
    _stamp(state, "persist", started, {"saved": result.get("saved", 0) if isinstance(result, dict) else 0})
    return state


async def finalize(state: StudyPathState) -> StudyPathState:
    started = time.perf_counter()
    recs = state.get("recommendations") or []
    buckets: dict[str, int] = {}
    for r in recs:
        buckets[r["bucket"]] = buckets.get(r["bucket"], 0) + 1
    state["notes"] = (state.get("notes") or []) + [
        f"{len(recs)} recommendations: " + ", ".join(f"{v} {k}" for k, v in buckets.items())
    ]
    _stamp(state, "finalize", started, {"returned": len(recs)})
    return state


# --------------------------------------------------------------------------- graph
def build_graph():
    g = StateGraph(StudyPathState)
    g.add_node("load_context", load_context)
    g.add_node("parse_intent", parse_intent)
    g.add_node("live_research", live_research)
    g.add_node("research", research)
    g.add_node("gather_requirements", gather_requirements)
    g.add_node("evaluate_and_rank", evaluate_and_rank)
    g.add_node("explain", explain)
    g.add_node("persist", persist)
    g.add_node("finalize", finalize)

    g.add_edge(START, "load_context")
    g.add_edge("load_context", "parse_intent")
    g.add_edge("parse_intent", "live_research")
    g.add_edge("live_research", "research")
    g.add_edge("research", "gather_requirements")
    g.add_edge("gather_requirements", "evaluate_and_rank")
    g.add_edge("evaluate_and_rank", "explain")
    g.add_edge("explain", "persist")
    g.add_edge("persist", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


async def run_agent1(*, user_id: str, student_profile: dict[str, Any],
                     preferences: dict[str, Any], custom_instructions: str | None = None,
                     overrides: dict[str, Any] | None = None, limit: int = 12,
                     use_llm: bool | None = None) -> StudyPathState:
    """Entry point used by the API, scripts and tests."""
    graph = get_graph()
    initial: StudyPathState = {
        "user_id": user_id,
        "student_profile": student_profile,
        "preferences": preferences,
        "custom_instructions": custom_instructions or "",
        "overrides": overrides or {},
        "limit": limit,
        "use_llm": use_llm,
        "trace": [],
        "notes": [],
    }
    return await graph.ainvoke(initial)