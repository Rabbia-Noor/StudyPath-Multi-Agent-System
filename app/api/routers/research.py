"""Research, recommendations, comparison, saved programs (Modules 2 + 3)."""
from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.agent1_workflow import run_agent1
from app.api.deps import current_user
from app.db.base import get_db
from app.db.models import Recommendation, RecommendationRun, User
from app.schemas import (
    ProgramDetailOut,
    ProgramOut,
    RecommendationCardOut,
    RecommendationOut,
    SearchRequest,
    SearchResponse,
    UniversityOut,
)
from app.services import applications as apps_svc
from app.services import catalog as catalog_svc
from app.services import users as users_svc

router = APIRouter(prefix="/api", tags=["research"])


# --------------------------------------------------------------------------- catalog browse
@router.get("/catalog/meta")
def catalog_meta() -> dict[str, Any]:
    from app.mcp_server.server import catalog_meta as meta_tool
    return meta_tool()


@router.get("/catalog/programs")
def list_programs(country: str | None = None, degree_level: str | None = None,
                  field: str | None = None, q: str | None = None,
                  limit: int = 100) -> dict[str, Any]:
    programs = catalog_svc.search_programs(
        countries=[country] if country else None, degree_level=degree_level,
        field=field, limit=limit,
    )
    if q:
        ql = q.lower()
        programs = [p for p in programs
                    if ql in p["name"].lower() or ql in (p["university_name"] or "").lower()
                    or ql in (p["field"] or "").lower() or ql in (p["country"] or "").lower()]
    return {"count": len(programs), "programs": programs}


@router.get("/catalog/programs/{program_id}", response_model=ProgramDetailOut)
def program_detail(program_id: str, db: Session = Depends(get_db)) -> ProgramDetailOut:
    program = catalog_svc.get_program(program_id, db)
    if program is None:
        raise HTTPException(404, "Programme not found")
    return _program_detail(program)


def _program_detail(program: dict[str, Any]) -> ProgramDetailOut:
    university = UniversityOut(
        id=program["university_id"], name=program["university_name"],
        country=program["country"], city=program.get("city"),
        website=program.get("website"), is_public=program.get("is_public"),
        ranking_note=program.get("ranking_note"),
    )
    return ProgramDetailOut(
        program=ProgramOut.model_validate(program),
        university=university,
        requirements=program.get("requirements", []),
        scholarships=program.get("scholarships", []),
        sources=program.get("sources", []),
    )


# --------------------------------------------------------------------------- Agent 1
@router.post("/research/search", response_model=SearchResponse)
async def search(payload: SearchRequest, user: User = Depends(current_user),
                 db: Session = Depends(get_db)) -> SearchResponse:
    """Run Agent 1 for the current student (profile + optional custom instructions)."""
    profile = users_svc.profile_to_dict(users_svc.get_profile_row(db, user.id))
    prefs = users_svc.preferences_to_dict(users_svc.get_preference_row(db, user.id))

    overrides: dict[str, Any] = {}
    if payload.override_countries:
        overrides["override_countries"] = payload.override_countries
    if payload.override_budget is not None:
        overrides["override_budget"] = payload.override_budget
    if payload.override_currency:
        overrides["override_currency"] = payload.override_currency
    if payload.override_field:
        overrides["override_field"] = payload.override_field
    if payload.override_degree:
        overrides["override_degree"] = payload.override_degree
    overrides["include_not_eligible"] = payload.include_not_eligible

    started = time.perf_counter()
    state = await run_agent1(
        user_id=user.id, student_profile=profile, preferences=prefs,
        custom_instructions=payload.custom_instructions, overrides=overrides,
        limit=payload.limit, use_llm=payload.use_llm,
    )
    duration_ms = int((time.perf_counter() - started) * 1000)

    run_id = state["run_id"]
    parsed = state.get("parsed_intent") or {}

    # store the run record
    run = RecommendationRun(
        id=run_id, user_id=user.id, custom_instructions=payload.custom_instructions,
        search_preferences=parsed.get("effective_preferences") or {},
        parsed_intent={k: v for k, v in parsed.items() if k != "effective_preferences"},
        candidates_considered=len(state.get("candidate_programs") or []),
        returned=len(state.get("recommendations") or []),
        duration_ms=duration_ms, trace=state.get("trace") or [], status="completed",
    )
    db.merge(run)
    db.commit()

    excluded = apps_svc.excluded_ids(db, user.id)
    cards = _cards_for_run(db, run_id, excluded)
    apps_svc.log(db, user.id, "agent1", "research_completed",
                 {"run_id": run_id, "returned": len(cards), "duration_ms": duration_ms},
                 duration_ms=duration_ms)

    counts: dict[str, int] = {}
    for card in cards:
        counts[card.recommendation.bucket] = counts.get(card.recommendation.bucket, 0) + 1

    return SearchResponse(
        run_id=run_id, duration_ms=duration_ms,
        intent={k: v for k, v in parsed.items() if k != "effective_preferences"}
        | {"effective_preferences": parsed.get("effective_preferences") or {}},
        trace=state.get("trace") or [],
        candidates_considered=len(state.get("candidate_programs") or []),
        recommendations=cards, counts=counts,
        llm_used=bool(state.get("llm_used")), notes=state.get("notes") or [],
    )


def _cards_for_run(db: Session, run_id: str, excluded: set[str] | None = None) -> list[RecommendationCardOut]:
    excluded = excluded or set()
    rows = db.execute(
        select(Recommendation).where(Recommendation.run_id == run_id)
    ).scalars().all()

    order = {"eligible": 0, "potentially_eligible": 1, "not_eligible": 2}
    rows = sorted([r for r in rows if r.program_id not in excluded],
                  key=lambda r: (order.get(r.eligibility, 3), -r.score))

    cards: list[RecommendationCardOut] = []
    for r in rows:
        program = catalog_svc.get_program(r.program_id, db)
        if not program:
            continue
        university = UniversityOut(
            id=program["university_id"], name=program["university_name"],
            country=program["country"], city=program.get("city"), website=program.get("website"),
            is_public=program.get("is_public"), ranking_note=program.get("ranking_note"),
        )
        cards.append(RecommendationCardOut(
            recommendation=RecommendationOut.model_validate(r),
            program=ProgramOut.model_validate(program),
            university=university,
            requirements=program.get("requirements", []),
            scholarships=program.get("scholarships", []),
        ))
    return cards


@router.get("/research/runs/latest", response_model=SearchResponse)
def latest_run(user: User = Depends(current_user), db: Session = Depends(get_db)) -> SearchResponse:
    run = apps_svc.latest_run(db, user.id)
    if run is None:
        raise HTTPException(404, "No research run yet")
    cards = _cards_for_run(db, run.id, apps_svc.excluded_ids(db, user.id))
    counts: dict[str, int] = {}
    for card in cards:
        counts[card.recommendation.bucket] = counts.get(card.recommendation.bucket, 0) + 1
    return SearchResponse(
        run_id=run.id, duration_ms=run.duration_ms or 0,
        intent={**(run.parsed_intent or {}), "effective_preferences": run.search_preferences or {}},
        trace=run.trace or [], candidates_considered=run.candidates_considered,
        recommendations=cards, counts=counts, llm_used=False, notes=[],
    )


@router.get("/research/runs/{run_id}", response_model=SearchResponse)
def get_run(run_id: str, user: User = Depends(current_user),
            db: Session = Depends(get_db)) -> SearchResponse:
    run = db.get(RecommendationRun, run_id)
    if run is None or run.user_id != user.id:
        raise HTTPException(404, "Run not found")
    cards = _cards_for_run(db, run.id, apps_svc.excluded_ids(db, user.id))
    counts: dict[str, int] = {}
    for card in cards:
        counts[card.recommendation.bucket] = counts.get(card.recommendation.bucket, 0) + 1
    return SearchResponse(
        run_id=run.id, duration_ms=run.duration_ms or 0,
        intent={**(run.parsed_intent or {}), "effective_preferences": run.search_preferences or {}},
        trace=run.trace or [], candidates_considered=run.candidates_considered,
        recommendations=cards, counts=counts, llm_used=False, notes=[],
    )


# --------------------------------------------------------------------------- compare / eligible-check
@router.get("/recommendations/eligibility/{program_id}")
def check_eligibility(program_id: str, user: User = Depends(current_user),
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    """Ad-hoc eligibility check of the student's saved profile against any programme."""
    from app.domain.eligibility import evaluate
    from app.domain.scoring import estimate_annual_cost, match_scholarships

    program = catalog_svc.get_program(program_id, db)
    if program is None:
        raise HTTPException(404, "Programme not found")
    profile = users_svc.profile_to_dict(users_svc.get_profile_row(db, user.id))
    prefs = users_svc.preferences_to_dict(users_svc.get_preference_row(db, user.id))
    result = evaluate(profile, program)
    result["scholarship_matches"] = match_scholarships(profile, prefs, program.get("scholarships") or [])
    result["cost"] = estimate_annual_cost(program, prefs.get("currency") or "EUR")
    return result


# --------------------------------------------------------------------------- saved
@router.post("/saved/{program_id}")
def save_program(program_id: str, recommendation_id: str | None = None,
                 user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    if catalog_svc.get_program(program_id, db) is None:
        raise HTTPException(404, "Programme not found")
    bucket = None
    if recommendation_id:
        rec = db.get(Recommendation, recommendation_id)
        bucket = rec.bucket if rec else None
    row = apps_svc.save_program(db, user.id, program_id, recommendation_id, bucket)
    apps_svc.log(db, user.id, "api", "program_saved", {"program_id": program_id})
    return {"saved": True, "id": row.id, "program_id": program_id}


@router.delete("/saved/{program_id}")
def unsave_program(program_id: str, user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"removed": apps_svc.unsave_program(db, user.id, program_id)}


@router.post("/excluded/{program_id}")
def exclude_program(program_id: str, reason: str | None = None,
                    user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    apps_svc.exclude_program(db, user.id, program_id, reason)
    apps_svc.unsave_program(db, user.id, program_id)
    return {"excluded": True, "program_id": program_id}


@router.get("/saved")
def list_saved(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict[str, Any]:
    out = []
    for row in apps_svc.saved_rows(db, user.id):
        program = catalog_svc.get_program(row.program_id, db)
        if not program:
            continue
        app_row = apps_svc.get_by_program(db, user.id, row.program_id)
        out.append({
            "saved_id": row.id, "saved_at": row.created_at.isoformat() if row.created_at else None,
            "bucket_at_save": row.bucket_at_save, "note": row.note,
            "program": program,
            "application_id": app_row.id if app_row else None,
            "application_status": app_row.status if app_row else None,
        })
    return {"count": len(out), "items": out}
