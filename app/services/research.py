"""Member 2: save discovered programmes with provenance (needs_verification)."""
from __future__ import annotations

import re
from datetime import date
from typing import Any

from sqlalchemy import select

from app.db.base import session_scope
from app.db.models import Program, ProgramRequirement, Source, University


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def save_discovered_program(record: dict[str, Any], university_name: str | None = None,
                            country: str | None = None) -> dict[str, Any]:
    """Upsert a discovered programme. Always stored as needs_verification."""
    uni_id = record.get("university_id")
    name = record.get("name")
    if not uni_id or not name or name == "Untitled programme":
        return {"ok": False, "error": "university_id and a real programme name are required"}

    with session_scope() as db:
        if db.get(University, uni_id) is None:
            if not (university_name and country):
                return {"ok": False, "error": "university not found; pass university_name and country"}
            db.add(University(id=uni_id, name=university_name, country=country))
            db.flush()

        old = db.execute(
            select(Program).where(Program.university_id == uni_id, Program.name == name)
        ).scalars().first()
        if old is not None:
            db.delete(old)
            db.flush()

        pid = f"{uni_id}-{_slug(name)}"[:80]
        prog = Program(
            id=pid, university_id=uni_id, name=name,
            degree_level=record.get("degree_level") or "Unknown",
            field=record.get("field") or "Unspecified",
            duration_years=record.get("duration_years"),
            study_mode=record.get("study_mode") or "On-campus",
            language_of_instruction=record.get("language_of_instruction") or "English",
            annual_tuition=record.get("annual_tuition"),
            currency=record.get("currency") or "EUR",
            application_deadline=record.get("application_deadline"),
            intakes=record.get("intakes") or [],
            official_program_url=record.get("official_program_url"),
            official_requirements_url=record.get("official_requirements_url"),
            source_type=record.get("source_type") or "web_extraction",
            last_verified=record.get("last_verified") or date.today().isoformat(),
            verification_note=record.get("verification_note"),
            data_quality="needs_verification",
        )
        db.add(prog)
        db.flush()

        for r in record.get("requirements", []):
            db.add(ProgramRequirement(
                program_id=pid, kind=r["kind"], label=r["label"], value=r.get("value"),
                numeric_value=r.get("numeric_value"), priority=r.get("priority", "mandatory"),
                verified=False, note=r.get("note"),
            ))
        if record.get("official_program_url"):
            db.add(Source(
                program_id=pid, url=record["official_program_url"],
                source_type=record.get("source_type") or "web_extraction",
                title=name, last_verified=prog.last_verified,
            ))
    return {"ok": True, "program_id": pid, "data_quality": "needs_verification"}
def verify_program(program_id: str, note: str | None = None) -> dict[str, Any]:
    """Mark a programme and its requirements as human-verified."""
    with session_scope() as db:
        prog = db.get(Program, program_id)
        if prog is None:
            return {"ok": False, "error": "program_not_found"}
        prog.data_quality = "verified"
        prog.last_verified = date.today().isoformat()
        if note:
            prog.verification_note = note
        rows = db.execute(
            select(ProgramRequirement).where(ProgramRequirement.program_id == program_id)
        ).scalars().all()
        for r in rows:
            r.verified = True
    return {"ok": True, "program_id": program_id, "data_quality": "verified"}