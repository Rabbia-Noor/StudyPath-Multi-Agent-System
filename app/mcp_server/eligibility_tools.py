"""MCP tools — Member 3 (Eligibility & Recommendation System).

Plain callables, usable in-process AND registered on FastMCP.
Everything here is deterministic: no LLM touches a comparison or a number.

Tools
-----
check_eligibility    one profile vs one programme -> verdict + per-requirement checks
recommend_programs   ranked, explained shortlist for a student
compare_programs     side-by-side comparison of 2-4 programmes
"""
from __future__ import annotations

from typing import Any

from app.domain.eligibility import evaluate as evaluate_eligibility
from app.mcp_server.server import _err, _ok, catalog_search, score_programs
from app.services import catalog as catalog_svc

MAX_COMPARE = 4


def check_eligibility(profile: dict[str, Any], program_id: str) -> dict[str, Any]:
    """Check one student profile against one programme.

    Returns eligible / potentially_eligible / not_eligible / unknown, every
    requirement check, and what information is missing or failed.
    """
    program = catalog_svc.get_program(program_id)
    if program is None:
        return _err("program_not_found", program_id=program_id)
    elig = evaluate_eligibility(profile or {}, program)
    return _ok(
        program_id=program_id,
        program_name=program.get("name"),
        university_name=program.get("university_name"),
        eligibility=elig["eligibility"],
        summary=elig["summary"],
        checks=elig["checks"],
        missing_info=elig["missing_info"],
        failed=elig["failed"],
        process_steps=elig["process_steps"],
        passed_count=elig["passed_count"],
        mandatory_count=elig["mandatory_count"],
    )


def recommend_programs(profile: dict[str, Any], preferences: dict[str, Any] | None = None,
                       parsed_intent: dict[str, Any] | None = None, limit: int = 10,
                       include_excluded: bool = False) -> dict[str, Any]:
    """Rank programmes for a student and explain why each one is recommended.

    Not-eligible programmes are hidden unless include_excluded is true.
    """
    preferences = preferences or {}
    parsed_intent = parsed_intent or {}

    found = catalog_search(
        countries=preferences.get("preferred_countries") or None,
        degree_level=preferences.get("desired_degree"),
        limit=200,
    )
    ids = [p["id"] for p in found.get("programs", [])]
    if not ids:  # preferences too narrow -> fall back to the whole catalog
        ids = [p["id"] for p in catalog_svc.list_programs()]

    scored = score_programs(profile or {}, preferences, parsed_intent, ids)
    results = scored.get("results", [])

    counts: dict[str, int] = {}
    for r in results:
        counts[r["eligibility"]] = counts.get(r["eligibility"], 0) + 1

    if not include_excluded:
        results = [r for r in results if r["eligibility"] != "not_eligible"]
    results = results[: max(1, int(limit))]

    for rank, r in enumerate(results, start=1):
        program = catalog_svc.get_program(r["program_id"]) or {}
        r["rank"] = rank
        r["program_name"] = program.get("name")
        r["university_name"] = program.get("university_name")
        r["country"] = program.get("country")

    return _ok(recommendations=results, count=len(results),
               candidates_considered=len(ids), counts=counts)


def compare_programs(profile: dict[str, Any], preferences: dict[str, Any] | None,
                     program_ids: list[str]) -> dict[str, Any]:
    """Compare 2-4 programmes side by side (eligibility, cost, deadline, funding, score)."""
    preferences = preferences or {}
    ids = list(dict.fromkeys(program_ids or []))  # drop duplicates, keep order
    if len(ids) < 2:
        return _err("need_at_least_two_programs")
    if len(ids) > MAX_COMPARE:
        return _err(f"max_{MAX_COMPARE}_programs", received=len(ids))

    scored = score_programs(profile or {}, preferences, {}, ids)
    by_id = {r["program_id"]: r for r in scored.get("results", [])}

    rows: list[dict[str, Any]] = []
    for pid in ids:
        program = catalog_svc.get_program(pid)
        r = by_id.get(pid)
        if program is None or r is None:
            continue
        rows.append({
            "program_id": pid,
            "program_name": program.get("name"),
            "university_name": program.get("university_name"),
            "country": program.get("country"),
            "degree_level": program.get("degree_level"),
            "field": program.get("field"),
            "duration_years": program.get("duration_years"),
            "annual_tuition": program.get("annual_tuition"),
            "currency": program.get("currency"),
            "estimated_annual_cost": r["estimated_annual_cost"],
            "cost_currency": r["cost_currency"],
            "application_deadline": program.get("application_deadline"),
            "intakes": program.get("intakes"),
            "eligibility": r["eligibility"],
            "score": r["score"],
            "bucket": r["bucket"],
            "missing_info": r["missing_info"],
            "failed": r["failed"],
            "scholarship_count": len(r["scholarship_matches"]),
            "top_scholarship": (r["scholarship_matches"][0]["name"]
                                if r["scholarship_matches"] else None),
            "official_program_url": program.get("official_program_url"),
        })

    if len(rows) < 2:
        return _err("programs_not_found", requested=ids)

    def _best(key: str, lowest: bool = False) -> str | None:
        pool = [x for x in rows if x.get(key) is not None]
        if not pool:
            return None
        pick = min(pool, key=lambda x: x[key]) if lowest else max(pool, key=lambda x: x[key])
        return pick["program_id"]

    summary = {
        "highest_score": _best("score"),
        "lowest_cost": _best("estimated_annual_cost", lowest=True),
    }
    return _ok(programs=rows, count=len(rows), summary=summary)


def save_program(user_id: str, program_id: str, recommendation_id: str | None = None,
                 bucket_at_save: str | None = None, note: str | None = None) -> dict[str, Any]:
    """Save a programme to the student's shortlist (saving twice just updates the note)."""
    from sqlalchemy import select

    from app.db.base import session_scope
    from app.db.models import SavedProgram, User

    if catalog_svc.get_program(program_id) is None:
        return _err("program_not_found", program_id=program_id)

    with session_scope() as db:
        if db.get(User, user_id) is None:
            return _err("user_not_found", user_id=user_id)
        row = db.execute(
            select(SavedProgram).where(SavedProgram.user_id == user_id,
                                       SavedProgram.program_id == program_id)
        ).scalar_one_or_none()
        if row is not None:
            if note is not None:
                row.note = note
            return _ok(saved=True, already_saved=True, saved_id=row.id, program_id=program_id)
        row = SavedProgram(user_id=user_id, program_id=program_id,
                           recommendation_id=recommendation_id,
                           bucket_at_save=bucket_at_save, note=note)
        db.add(row)
        db.flush()
        return _ok(saved=True, already_saved=False, saved_id=row.id, program_id=program_id)


def list_saved_programs(user_id: str) -> dict[str, Any]:
    """List the student's saved programmes (newest first) with key programme details."""
    from sqlalchemy import select

    from app.db.base import session_scope
    from app.db.models import SavedProgram

    with session_scope() as db:
        rows = db.execute(
            select(SavedProgram).where(SavedProgram.user_id == user_id)
            .order_by(SavedProgram.created_at.desc())
        ).scalars().all()
        saved = [{"id": r.id, "program_id": r.program_id, "bucket_at_save": r.bucket_at_save,
                  "note": r.note, "recommendation_id": r.recommendation_id} for r in rows]

    items: list[dict[str, Any]] = []
    for s in saved:
        p = catalog_svc.get_program(s["program_id"]) or {}
        items.append({
            **s,
            "program_name": p.get("name"),
            "university_name": p.get("university_name"),
            "country": p.get("country"),
            "annual_tuition": p.get("annual_tuition"),
            "currency": p.get("currency"),
            "application_deadline": p.get("application_deadline"),
        })
    return _ok(saved=items, count=len(items))


def remove_saved_program(user_id: str, program_id: str) -> dict[str, Any]:
    """Remove a programme from the shortlist. Never touches an existing application."""
    from sqlalchemy import select

    from app.db.base import session_scope
    from app.db.models import SavedProgram

    with session_scope() as db:
        row = db.execute(
            select(SavedProgram).where(SavedProgram.user_id == user_id,
                                       SavedProgram.program_id == program_id)
        ).scalar_one_or_none()
        if row is None:
            return _ok(removed=False, reason="not_saved")
        db.delete(row)
    return _ok(removed=True, program_id=program_id)


AGENT3_TOOLS = {
    "check_eligibility": check_eligibility,
    "recommend_programs": recommend_programs,
    "compare_programs": compare_programs,
    "save_program": save_program,
    "list_saved_programs": list_saved_programs,
    "remove_saved_program": remove_saved_program,
}


def build_server():
    from fastmcp import FastMCP

    mcp = FastMCP(
        "studypath-agent3-eligibility",
        instructions=(
            "Eligibility checking, ranked recommendations and programme comparison for StudyPath. "
            "All results are deterministic and explained by the underlying requirement checks."
        ),
    )
    for name, fn in AGENT3_TOOLS.items():
        mcp.tool(fn, name=name, description=(fn.__doc__ or "").strip())
    return mcp