"""MCP tools — Agent 1 (University Research & Discovery + Eligibility & Matching).

Each function is a plain Python callable that is BOTH:
  * registered on the FastMCP server (when running with MCP transport), and
  * callable directly in-process (default, lowest latency).

Batching is deliberate: the graph makes 4 tool calls total instead of
O(programs) round-trips, which keeps the pipeline fast under either transport.
"""
from __future__ import annotations

import json
from typing import Any

from app.db.base import session_scope
from app.domain import intent as intent_mod
from app.domain.eligibility import evaluate as evaluate_eligibility
from app.domain.scoring import build_reasons, match_scholarships, score_program
from app.services import catalog as catalog_svc


def _ok(**kw: Any) -> dict[str, Any]:
    return {"ok": True, **kw}


def _err(message: str, **kw: Any) -> dict[str, Any]:
    return {"ok": False, "error": message, **kw}


# --------------------------------------------------------------------------- tools
def catalog_search(countries: list[str] | None = None, degree_level: str | None = None,
                   field: str | None = None, max_tuition: float | None = None,
                   currency: str = "EUR", intake: str | None = None,
                   study_mode: str | None = None, limit: int = 100) -> dict[str, Any]:
    """Search the verified programme catalog. Returns matching programmes (wide recall)."""
    programs = catalog_svc.search_programs(
        countries=countries or None, degree_level=degree_level, field=field,
        max_tuition=max_tuition, currency=currency, intake=intake,
        study_mode=study_mode, limit=limit,
    )
    # return a compact projection: the full bundle comes from program_bundles
    compact = [
        {
            "id": p["id"], "name": p["name"], "university_id": p["university_id"],
            "university_name": p["university_name"], "country": p["country"],
            "city": p["city"], "is_public": p["is_public"], "degree_level": p["degree_level"],
            "field": p["field"], "duration_years": p["duration_years"],
            "annual_tuition": p["annual_tuition"], "currency": p["currency"],
            "application_deadline": p["application_deadline"], "intakes": p["intakes"],
            "official_program_url": p["official_program_url"],
            "last_verified": p["last_verified"], "data_quality": p["data_quality"],
        }
        for p in programs
    ]
    return _ok(programs=compact, count=len(compact))


def program_bundles(program_ids: list[str]) -> dict[str, Any]:
    """Fetch full programme bundles (requirements, scholarships, sources) in one call."""
    bundles: dict[str, Any] = {}
    missing: list[str] = []
    for pid in program_ids:
        p = catalog_svc.get_program(pid)
        if p is None:
            missing.append(pid)
            continue
        bundles[pid] = {
            "program": {k: v for k, v in p.items() if k not in ("requirements", "scholarships", "sources")},
            "requirements": p["requirements"],
            "scholarships": p["scholarships"],
            "sources": p["sources"],
        }
    return _ok(bundles=bundles, missing=missing, count=len(bundles))


#: Sort order for eligibility verdicts (best first). `unknown` sits between
#: potentially_eligible and not_eligible.
ELIGIBILITY_RANK = {"eligible": 0, "potentially_eligible": 1, "unknown": 2, "not_eligible": 3}


def score_programs(profile: dict[str, Any], preferences: dict[str, Any],
                   parsed_intent: dict[str, Any], program_ids: list[str]) -> dict[str, Any]:
    """Eligibility + affordability + ranking for a batch of programmes.

    Deterministic: no LLM is involved in any comparison or number here.
    """
    results: list[dict[str, Any]] = []
    for pid in program_ids:
        program = catalog_svc.get_program(pid)
        if program is None:
            continue

        elig = evaluate_eligibility(profile, program)
        schol_matches = match_scholarships(profile, preferences, program.get("scholarships") or [])
        scoring = score_program(profile, preferences, program, elig, parsed_intent, schol_matches)
        reasons = build_reasons(program, elig, scoring, preferences, schol_matches)

        results.append({
            "program_id": pid,
            "eligibility": elig["eligibility"],
            "eligibility_summary": elig["summary"],
            "checks": elig["checks"],
            "missing_info": elig["missing_info"],
            "failed": elig["failed"],
            "preferred_gaps": elig["preferred_gaps"],
            "mandatory_count": elig["mandatory_count"],
            "passed_count": elig["passed_count"],
            "bucket": scoring["bucket"],
            "score": scoring["score"],
            "score_breakdown": scoring["score_breakdown"],
            "reasons": reasons,
            "estimated_annual_cost": scoring["estimated_annual_cost"],
            "cost_currency": scoring["cost_currency"],
            "cost_detail": scoring["cost_detail"],
            "scholarship_matches": schol_matches,
        })

    # sort AFTER the loop: best eligibility first, then highest score
    results.sort(key=lambda r: (ELIGIBILITY_RANK.get(r["eligibility"], 99), -r["score"]))
    return _ok(results=results, count=len(results))


def persist_recommendations(user_id: str, run_id: str, items: list[dict[str, Any]],
                            profile_snapshot: dict[str, Any], prompt: str | None = None) -> dict[str, Any]:
    """Freeze recommendation results + their requirement snapshot (history is immutable)."""
    from app.db.models import Recommendation, User

    saved = 0
    with session_scope() as db:
        # FK-safe: results are only persisted for an existing student account.
        # (The graph can also be run standalone, e.g. in tests/scripts, without a user.)
        if db.get(User, user_id) is None:
            return _ok(saved=0, skipped="user_not_found")
        for item in items:
            program = catalog_svc.get_program(item["program_id"], db) or {}
            db.add(Recommendation(
                run_id=run_id, user_id=user_id, program_id=item["program_id"],
                eligibility=item["eligibility"], bucket=item["bucket"], score=item["score"],
                score_breakdown=item.get("score_breakdown") or {},
                checks=item.get("checks") or [],
                reasons=item.get("reasons") or [],
                missing_info=item.get("missing_info") or [],
                estimated_annual_cost=item.get("estimated_annual_cost"),
                cost_currency=item.get("cost_currency"),
                scholarship_matches=item.get("scholarship_matches") or [],
                requirement_snapshot={
                    "program": {k: v for k, v in program.items()
                               if k not in ("requirements", "scholarships", "sources")},
                    "requirements": program.get("requirements") or [],
                    "scholarships": program.get("scholarships") or [],
                    "captured_at": program.get("last_verified"),
                },
                profile_snapshot=profile_snapshot,
                prompt_snapshot=prompt,
                explanation_source=item.get("explanation_source", "template"),
                run_duration_ms=item.get("run_duration_ms"),
            ))
            saved += 1
    return _ok(saved=saved)


def catalog_meta() -> dict[str, Any]:
    """Catalog health/metadata — used by the dashboard and health checks."""
    stats = catalog_svc.catalog_stats()
    programs = catalog_svc.list_programs()
    return _ok(
        **stats,
        fields=sorted({p["field"] for p in programs}),
        degree_levels=sorted({p["degree_level"] for p in programs}),
    )


def parse_student_intent(text: str | None, profile: dict[str, Any] | None = None,
                         preferences: dict[str, Any] | None = None) -> dict[str, Any]:
    """Turn the optional custom prompt into structured intent + conflicts."""
    result = intent_mod.parse_intent(text, profile or {}, preferences or {})
    return _ok(**result)


AGENT1_TOOLS = {
    "catalog_search": catalog_search,
    "program_bundles": program_bundles,
    "score_programs": score_programs,
    "persist_recommendations": persist_recommendations,
    "catalog_meta": catalog_meta,
    "parse_student_intent": parse_student_intent,
}


# --------------------------------------------------------------------------- FastMCP server
def build_server():
    from fastmcp import FastMCP

    mcp = FastMCP(
        "studypath-agent1-research",
        instructions=(
            "University research, eligibility checking and recommendation ranking tools for "
            "StudyPath. All comparisons are deterministic; every result carries source URLs."
        ),
    )
    for name, fn in AGENT1_TOOLS.items():
        mcp.tool(fn, name=name, description=(fn.__doc__ or "").strip())
    return mcp


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(list(AGENT1_TOOLS), indent=2))