"""Member 2: LLM extraction of a programme record from an official page."""
from __future__ import annotations

import asyncio
import time
from typing import Any

from app.services import discovery as discovery_svc
from app.services.llm import llm

SYSTEM = (
    "You extract university programme data from web page text. Return ONLY a JSON object. "
    "Use ONLY facts explicitly written in the text. If a fact is not found, use null. "
    "Never guess or invent. If tuition differs for EU and non-EU students, give the non-EU amount."
    " Use kind min_cgpa ONLY for a general minimum grade for all applicants; a grade limited to a"
    " specific group of applicants must use kind other and say the group in the label."
    " For field use the plain subject area (for example Computer Science, Data Science, Electrical Engineering),"
    " not a faculty name."
)

SCHEMA_HINT = """Keys:
name (official programme title), field (e.g. Computer Science), degree_level (Masters/Bachelors/Doctoral),
duration_years (number), annual_tuition (number), currency (EUR/USD/GBP),
application_deadline (YYYY-MM-DD or text), intakes (list like "Autumn 2027"),
language_of_instruction,
requirements: list of {kind, label, value, numeric_value, priority}
  kind one of: min_cgpa, required_degree, required_field, ielts, toefl, gre, gmat, work_experience, portfolio, interview, other
  priority: mandatory or preferred,
scholarships: list of {name, coverage (full/partial/tuition_waiver/stipend), amount_per_year, eligibility, deadline, url}"""

SCALARS = ("name", "field", "degree_level", "duration_years", "annual_tuition", "currency",
           "application_deadline", "language_of_instruction")


async def _extract(text: str) -> dict[str, Any] | None:
    user = f"{SCHEMA_HINT}\n\nPAGE TEXT:\n{text[:45000]}"
    data = await llm.complete_json(SYSTEM, user, max_tokens=3000)
    return data if isinstance(data, dict) else None


def discover_program_llm(url: str, *, name: str | None = None, university_id: str | None = None,
                         country: str | None = None,
                         extra_urls: list[str] | None = None) -> dict[str, Any]:
    """Fetch page(s), run regex extraction, then improve it with the LLM. Never raises."""
    try:
        text, method = discovery_svc.fetch_text(url)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"fetch_failed: {type(exc).__name__}: {exc}", "url": url}

    for extra in extra_urls or []:
        try:
            more, _ = discovery_svc.fetch_text(extra)
            text += f"\n\n=== ADDITIONAL OFFICIAL PAGE: {extra} ===\n\n{more}"
        except Exception:  # noqa: BLE001
            pass

    record = discovery_svc.extract_program_record(
        text, url, name=name, university_id=university_id, country=country)

    llm_used = False
    if llm.available:
        data = None
        for attempt in range(3):
            data = asyncio.run(_extract(text))
            if data:
                break
            time.sleep(3 * (attempt + 1))

        if data:
            llm_used = True
            for key in SCALARS:
                if data.get(key) is not None and not (key == "name" and name):
                    record[key] = data[key]
            if data.get("intakes"):
                record["intakes"] = data["intakes"]
            reqs = [
                {**r, "verified": False}
                for r in (data.get("requirements") or [])
                if isinstance(r, dict) and r.get("kind") and r.get("label")
            ]
            if reqs:
                record["requirements"] = reqs
            if data.get("scholarships"):
                record["scholarships"] = [s for s in data["scholarships"]
                                          if isinstance(s, dict) and s.get("name")]
            record["source_type"] = "web_extraction_llm"

    found = [f for f in ("name", "field", "degree_level", "annual_tuition",
                         "application_deadline", "intakes", "requirements", "scholarships")
             if record.get(f) and record.get(f) != "Untitled programme"]
    return {"ok": True, "url": url, "method": method, "llm_used": llm_used,
            "record": record, "fields_found": found, "needs_human_verification": True}