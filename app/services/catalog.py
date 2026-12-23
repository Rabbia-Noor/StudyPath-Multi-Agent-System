"""Catalog service: seed the verified catalog and query it as normalised dicts.

All Agent-1 tool functions (MCP tools and the in-process fallbacks) read through
this module, so the transport layer (MCP vs in-process) never changes the data
shape.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import PROJECT_ROOT, settings
from app.db.base import session_scope
from app.db.models import Program, ProgramRequirement, Scholarship, Source, University

CATALOG_PATH = PROJECT_ROOT / "data" / "catalog" / "catalog.json"

# Auto-seed disabled: the shipped catalog.json is no longer loaded at startup.
# Set to True (and restore catalog.json) if you want the pre-seeded catalog back.
AUTO_SEED_ENABLED = False


# --------------------------------------------------------------------------- seed
def seed_catalog(db: Session | None = None, *, force: bool = False) -> dict[str, int]:
    """Idempotently load data/catalog/catalog.json into the database."""
    if not AUTO_SEED_ENABLED or not CATALOG_PATH.exists():
        return {"universities": 0, "programs": 0, "scholarships": 0}

    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    created = {"universities": 0, "programs": 0, "scholarships": 0}

    def _seed(session: Session) -> dict[str, int]:
        for u in data.get("universities", []):
            if session.get(University, u["id"]) is None:
                session.add(University(
                    id=u["id"], name=u["name"], country=u["country"], city=u.get("city"),
                    website=u.get("website"), is_public=u.get("is_public"),
                    ranking_note=u.get("ranking_note"),
                ))
                created["universities"] += 1

        for p in data.get("programs", []):
            existing = session.get(Program, p["id"])
            if existing is not None and not force:
                continue
            if existing is not None and force:
                session.delete(existing)
                session.flush()
            prog = Program(
                id=p["id"], university_id=p["university_id"], name=p["name"],
                degree_level=p["degree_level"], field=p["field"],
                duration_years=p.get("duration_years"), study_mode=p.get("study_mode", "On-campus"),
                language_of_instruction=p.get("language_of_instruction", "English"),
                annual_tuition=p.get("annual_tuition"), currency=p.get("currency", "EUR"),
                application_deadline=p.get("application_deadline"), intakes=p.get("intakes") or [],
                application_fee=p.get("application_fee"), application_portal=p.get("application_portal"),
                official_program_url=p.get("official_program_url"),
                official_requirements_url=p.get("official_requirements_url"),
                source_type=p.get("source_type", "official"), last_verified=p.get("last_verified"),
                verification_note=p.get("verification_note"),
                data_quality=p.get("data_quality", "verified"),
            )
            session.add(prog)
            session.flush()

            for r in p.get("requirements", []):
                session.add(ProgramRequirement(
                    program_id=prog.id, kind=r["kind"], label=r["label"], value=r.get("value"),
                    numeric_value=r.get("numeric_value"), priority=r.get("priority", "mandatory"),
                    verified=r.get("verified", True), note=r.get("note"),
                ))
            for s in p.get("scholarships", []):
                session.add(Scholarship(
                    program_id=prog.id, name=s["name"], coverage=s.get("coverage", "partial"),
                    amount_per_year=s.get("amount_per_year"), currency=s.get("currency", "EUR"),
                    eligibility=s.get("eligibility"), min_cgpa=s.get("min_cgpa"),
                    deadline=s.get("deadline"),
                    requires_separate_application=s.get("requires_separate_application", False),
                    url=s.get("url"),
                ))
                created["scholarships"] += 1
            for src in p.get("sources", []):
                session.add(Source(
                    program_id=prog.id, url=src["url"], source_type=src.get("source_type", "official"),
                    title=src.get("title"), last_verified=src.get("last_verified"),
                ))
            created["programs"] += 1
        return created

    if db is not None:
        return _seed(db)
    with session_scope() as session:
        return _seed(session)


# --------------------------------------------------------------------------- serialisation
def _req_to_dict(r: ProgramRequirement) -> dict[str, Any]:
    return {
        "id": r.id, "kind": r.kind, "label": r.label, "value": r.value,
        "numeric_value": r.numeric_value, "priority": r.priority,
        "verified": r.verified, "note": r.note,
    }


def _schol_to_dict(s: Scholarship) -> dict[str, Any]:
    return {
        "id": s.id, "name": s.name, "coverage": s.coverage,
        "amount_per_year": s.amount_per_year, "currency": s.currency,
        "eligibility": s.eligibility, "min_cgpa": s.min_cgpa, "deadline": s.deadline,
        "requires_separate_application": s.requires_separate_application, "url": s.url,
    }


def program_to_dict(p: Program, *, include_children: bool = True) -> dict[str, Any]:
    """Flat, JSON-serialisable view used by agents, MCP tools and the API."""
    uni = p.university
    out: dict[str, Any] = {
        "id": p.id, "university_id": p.university_id, "university_name": uni.name if uni else None,
        "country": uni.country if uni else None, "city": uni.city if uni else None,
        "website": uni.website if uni else None, "is_public": uni.is_public if uni else None,
        "ranking_note": uni.ranking_note if uni else None,
        "name": p.name, "degree_level": p.degree_level, "field": p.field,
        "duration_years": p.duration_years, "study_mode": p.study_mode,
        "language_of_instruction": p.language_of_instruction,
        "annual_tuition": p.annual_tuition, "currency": p.currency,
        "application_deadline": p.application_deadline, "intakes": p.intakes or [],
        "application_fee": p.application_fee, "application_portal": p.application_portal,
        "official_program_url": p.official_program_url,
        "official_requirements_url": p.official_requirements_url,
        "source_type": p.source_type, "last_verified": p.last_verified,
        "verification_note": p.verification_note, "data_quality": p.data_quality,
    }
    if include_children:
        out["requirements"] = [_req_to_dict(r) for r in p.requirements]
        out["scholarships"] = [_schol_to_dict(s) for s in p.scholarships]
        out["sources"] = [
            {"url": s.url, "source_type": s.source_type, "title": s.title,
             "last_verified": s.last_verified}
            for s in getattr(p, "sources", []) or []
        ]
    return out


def _load_programs(db: Session, stmt) -> list[Program]:
    return list(db.execute(stmt).scalars().unique())


def _base_stmt():
    return select(Program).options(
        selectinload(Program.university),
        selectinload(Program.requirements),
        selectinload(Program.scholarships),
    )


# --------------------------------------------------------------------------- queries
def list_programs(db: Session | None = None) -> list[dict[str, Any]]:
    if db is None:
        with session_scope() as s:
            return list_programs(s)
    return [program_to_dict(p) for p in _load_programs(db, _base_stmt().order_by(Program.id))]


def get_program(program_id: str, db: Session | None = None) -> dict[str, Any] | None:
    if db is None:
        with session_scope() as s:
            return get_program(program_id, s)
    prog = db.execute(_base_stmt().where(Program.id == program_id)).scalars().unique().first()
    if prog is None:
        return None
    data = program_to_dict(prog)
    rows = db.execute(select(Source).where(Source.program_id == program_id)).scalars().all()
    data["sources"] = [
        {"url": r.url, "source_type": r.source_type, "title": r.title,
         "last_verified": r.last_verified} for r in rows
    ]
    return data


def search_programs(
    *,
    countries: list[str] | None = None,
    degree_level: str | None = None,
    field: str | None = None,
    max_tuition: float | None = None,
    currency: str = "EUR",
    intake: str | None = None,
    study_mode: str | None = None,
    limit: int = 100,
    db: Session | None = None,
) -> list[dict[str, Any]]:
    """Broad recall query used by Agent 1 (Stage 1). Recall is intentionally wide;
    fine-grained matching happens in the eligibility/scoring stage."""
    if db is None:
        with session_scope() as s:
            return search_programs(
                countries=countries, degree_level=degree_level, field=field,
                max_tuition=max_tuition, currency=currency, intake=intake,
                study_mode=study_mode, limit=limit, db=s,
            )

    stmt = _base_stmt().order_by(Program.id)
    if degree_level:
        stmt = stmt.where(Program.degree_level == degree_level)
    if study_mode:
        stmt = stmt.where(Program.study_mode == study_mode)

    programs = [program_to_dict(p) for p in _load_programs(db, stmt)]

    # Wide recall. Explicit country choice is treated as a constraint; budget and
    # intake are preferences, so they are relaxed first when nothing matches.
    if countries:
        wanted = {c.lower() for c in countries}
        strict = [p for p in programs if (p.get("country") or "").lower() in wanted]
    else:
        strict = programs

    ladder = [
        # (pool, use_budget, intake)
        (strict, True, intake),        # 1. everything as requested
        (strict, True, None),          # 2. drop the intake filter
        (strict, False, None),         # 3. drop the budget filter (scholarships may cover it)
        (programs, True, None),        # 4. last resort: search all countries on budget
        (programs, False, None),       # 5. everything
    ]
    for pool, use_budget, use_intake in ladder:
        if not pool:
            continue
        result = _post_filter(pool, field=field, max_tuition=max_tuition, currency=currency,
                              intake=use_intake, limit=limit, use_budget=use_budget)
        if result:
            return result
    return []


def _post_filter(programs: list[dict], *, field: str | None, max_tuition: float | None,
                 currency: str, intake: str | None, limit: int,
                 use_budget: bool = True) -> list[dict]:
    """Wide-recall filter. Ordering principle: an explicit country choice is a
    constraint; budget and intake are *preferences* that scoring and scholarship
    matching can still rescue, so they relax first."""
    from app.domain.normalize import convert, field_affinity, intake_matches, text_similarity

    out = programs
    if field:
        scored = [(max(field_affinity(field, p["field"]), text_similarity(field, p["name"])), p)
                  for p in out]
        # keep anything with at least weak relevance; wide recall by design
        scored = [x for x in scored if x[0] >= 0.15] or scored
        scored.sort(key=lambda x: (-x[0], x[1]["id"]))
        out = [p for _, p in scored]

    if use_budget and max_tuition is not None:
        def affordable(p: dict) -> bool:
            if p.get("annual_tuition") is None:
                return True                       # unknown -> keep for scoring stage
            t = convert(p["annual_tuition"], p.get("currency") or "EUR", currency)
            if t is None:
                return True
            # generous window: scoring performs the real affordability test
            if t <= max_tuition * 2.5:
                return True
            # a funded programme stays in the pool even if tuition is above budget —
            # scholarships can make it viable, and that is what the student asked for
            return bool(p.get("scholarships"))
        out = [p for p in out if affordable(p)]

    if intake and intake.lower() not in ("flexible", "any", ""):
        # soft filter: keep programmes whose intake status is unknown
        out = [p for p in out if intake_matches(intake, p.get("intakes")) is not False]

    return out[:limit]


def list_universities(db: Session | None = None) -> list[dict[str, Any]]:
    if db is None:
        with session_scope() as s:
            return list_universities(s)
    rows = db.execute(select(University).order_by(University.country, University.name)).scalars().all()
    return [
        {"id": u.id, "name": u.name, "country": u.country, "city": u.city, "website": u.website,
         "is_public": u.is_public, "ranking_note": u.ranking_note}
        for u in rows
    ]


def catalog_stats() -> dict[str, Any]:
    with session_scope() as db:
        programs = list_programs(db)
    return {
        "universities": len({p["university_id"] for p in programs}),
        "programs": len(programs),
        "countries": sorted({p["country"] for p in programs if p["country"]}),
        "scholarships": sum(len(p["scholarships"]) for p in programs),
        "last_verified": max((p["last_verified"] or "" for p in programs), default=None),
        "data_notice": json.loads(CATALOG_PATH.read_text(encoding="utf-8")).get("data_notice")
        if CATALOG_PATH.exists() else None,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def ensure_seeded() -> dict[str, int]:
    """Called at startup — no-op if auto-seed is disabled or catalog rows exist."""
    if not AUTO_SEED_ENABLED:
        return {"universities": 0, "programs": 0, "scholarships": 0}
    with session_scope() as db:
        count = db.execute(select(Program.id).limit(1)).first()
        if count is not None:
            return {"universities": 0, "programs": 0, "scholarships": 0}
        return seed_catalog(db)