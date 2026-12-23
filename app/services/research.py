"""Member 2: save discovered programmes with provenance (needs_verification)."""
from __future__ import annotations

import html
import re
from datetime import date
from typing import Any

from sqlalchemy import select

from app.db.base import session_scope
from app.db.models import (
    Program,
    ProgramRequirement,
    Scholarship,
    Source,
    University,
)

# Supported countries for autonomous discovery + persistence.
SUPPORTED_COUNTRIES = ("France", "Germany", "Italy", "United Kingdom")

_COUNTRY_ALIASES = {
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "great britain": "United Kingdom",
    "britain": "United Kingdom",
    "england": "United Kingdom",
    "united kingdom": "United Kingdom",
}


def _canonical_country(name: str | None) -> str | None:
    if not name:
        return None
    low = name.strip().lower()
    if low in _COUNTRY_ALIASES:
        return _COUNTRY_ALIASES[low]
    for c in SUPPORTED_COUNTRIES:
        if c.lower() == low:
            return c
    return None


_BLOCKED_DOMAINS = (
    "globaladmissions.com", "nbyula.com", "mastersportal.com", "studyportals.com",
    "shiksha.com", "idp.com", "yocket.com", "collegedunia.com", "leverageedu.com",
    "unign.com", "ardentoverseas.com", "life-in-germany.de", "lifeingermany.de",
)

_BAD_TITLE_RE = re.compile(
    r"\b(programs?\s+in|programmes?\s+in|universities\s+in|fees\s+programs?|"
    r"routes?\s+compared|compared|guide|how\s+to|worth\s+it|is\s+it|cost\s+of|"
    r"top\s+\d+|list\s+of|study\s+in|living\s+in|life\s+in)\b",
    re.I,
)

_CONDITIONAL_RE = re.compile(
    r"\b(non-?italian|exemption|exempt|waiver|if applicable|unless|optional|"
    r"citizenship|study plan|mobility|exchange)\b",
    re.I,
)

_ALT_ENGLISH_RE = re.compile(
    r"\b(duolingo|linguaskill|pte|pearson|toeic|cambridge|fce|cae|cpe|"
    r"b2\s*first|english\s+proficiency)\b",
    re.I,
)


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60]


def _bad_title(name: str | None) -> bool:
    if not name:
        return True
    name = html.unescape(name).strip()
    if len(name) < 3 or len(name) > 160 or name.endswith("?"):
        return True
    if _BAD_TITLE_RE.search(name):
        return True
    return False


def _blocked_url(url: str | None) -> bool:
    if not url:
        return False
    low = url.lower()
    return any(d in low for d in _BLOCKED_DOMAINS)


def _with_accommodation(record: dict[str, Any]) -> str | None:
    note = record.get("verification_note") or ""
    if record.get("accommodation"):
        note += f" Accommodation (from the page): {record['accommodation']}"
    return note.strip() or None


def _clean_requirements(reqs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_kinds: set[str] = set()
    seen_labels: set[str] = set()
    seen_keys: set[tuple[str, str, str]] = set()
    out: list[dict[str, Any]] = []

    for r in reqs or []:
        if not isinstance(r, dict):
            continue
        item = dict(r)
        kind = (item.get("kind") or "other").strip().lower()
        label = (item.get("label") or "Requirement").strip()
        value = str(item.get("value") or "").strip()
        context_text = " ".join(
            str(x) for x in (
                label,
                value,
                item.get("note"),
                item.get("applicant_category"),
                item.get("evidence_quote"),
            ) if x
        )

        prio = (item.get("priority") or "mandatory").strip().lower()
        if prio == "mandatory" and (
            _CONDITIONAL_RE.search(context_text)
            or (kind == "other" and _ALT_ENGLISH_RE.search(context_text))
        ):
            prio = "conditional"

        norm_label = re.sub(r"\s+", " ", re.sub(r"\s*\([^)]*\)\s*$", "", label.lower())).strip()
        dedup_key = (kind, norm_label, value.lower())
        if dedup_key in seen_keys or norm_label in seen_labels:
            continue

        if kind in ("ielts", "toefl", "gre", "gmat"):
            if kind in seen_kinds and prio != "mandatory":
                continue
            if kind in seen_kinds and prio == "mandatory":
                out = [
                    x for x in out
                    if not (
                        isinstance(x, dict)
                        and (x.get("kind") or "").lower() == kind
                        and (x.get("priority") or "").lower() != "mandatory"
                    )
                ]
            seen_kinds.add(kind)

        seen_keys.add(dedup_key)
        seen_labels.add(norm_label)

        item["kind"] = kind
        item["label"] = label
        item["priority"] = prio
        out.append(item)

    return out


def save_discovered_program(record: dict[str, Any], university_name: str | None = None,
                            country: str | None = None) -> dict[str, Any]:
    """Upsert a discovered programme. Always stored as needs_verification."""
    uni_id = record.get("university_id")
    name = record.get("name")

    if not uni_id or not name or name == "Untitled programme":
        return {"ok": False, "error": "university_id and a real programme name are required"}

    if _bad_title(name):
        return {"ok": False, "error": f"invalid programme title rejected: {name!r}"}

    if _blocked_url(record.get("official_program_url")):
        return {"ok": False, "error": "blocked aggregator/consultancy URL rejected"}

    raw_country = country or record.get("country")
    canon_country = _canonical_country(raw_country)
    if not canon_country:
        return {
            "ok": False,
            "error": f"country not supported: {raw_country!r} "
                     f"(supported: {', '.join(SUPPORTED_COUNTRIES)})",
        }
    country = canon_country
    record["country"] = country

    default_currency = "GBP" if country == "United Kingdom" else "EUR"

    with session_scope() as db:
        if db.get(University, uni_id) is None:
            if not (university_name and country):
                return {"ok": False,
                        "error": "university not found; pass university_name and country"}
            db.add(University(id=uni_id, name=university_name, country=country,
                              city=record.get("city")))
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
            currency=record.get("currency") or default_currency,
            application_deadline=record.get("application_deadline"),
            intakes=record.get("intakes") or [],
            official_program_url=record.get("official_program_url"),
            official_requirements_url=record.get("official_requirements_url"),
            source_type=record.get("source_type") or "web_extraction",
            last_verified=record.get("last_verified") or date.today().isoformat(),
            verification_note=_with_accommodation(record),
            data_quality="needs_verification",
        )
        db.add(prog)
        db.flush()

        for r in _clean_requirements(record.get("requirements", [])):
            db.add(ProgramRequirement(
                program_id=pid,
                kind=r.get("kind") or "other",
                label=r.get("label") or "Requirement",
                value=r.get("value"),
                numeric_value=r.get("numeric_value"),
                priority=r.get("priority", "mandatory"),
                verified=False,
                note=" | ".join(
                    str(value) for value in (
                        r.get("note"),
                        r.get("applicant_category"),
                        r.get("evidence_quote"),
                    ) if value
                ) or None,
            ))

        if record.get("official_program_url"):
            db.add(Source(
                program_id=pid,
                url=record["official_program_url"],
                source_type=record.get("source_type") or "web_extraction",
                title=name,
                last_verified=prog.last_verified,
            ))

        for s in record.get("scholarships", []) or []:
            if not isinstance(s, dict) or not s.get("name"):
                continue
            db.add(Scholarship(
                program_id=pid,
                name=s["name"],
                coverage=s.get("coverage") or "partial",
                amount_per_year=s.get("amount_per_year"),
                currency=s.get("currency") or prog.currency,
                eligibility=s.get("eligibility"),
                deadline=s.get("deadline"),
                url=s.get("url"),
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