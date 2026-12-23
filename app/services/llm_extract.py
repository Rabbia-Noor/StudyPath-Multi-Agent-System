"""Member 2: LLM extraction of a programme record from an official page."""
from __future__ import annotations

import asyncio
import re
import time
from datetime import date, datetime
from typing import Any

from app.services import discovery as discovery_svc
from app.services.llm import llm

SYSTEM = (
    "You extract structured university programme and admission information "
    "from supplied webpage or PDF text. Return ONLY one valid JSON object. "
    "Use only facts explicitly supported by the supplied text. Never guess. "
    "Use null for missing scalar values and [] for missing lists. "

    "PROGRAMME IDENTITY: "
    "Return the actual academic programme title, not an admission notice, "
    "PDF filename, document heading, university name, faculty name or breadcrumb. "
    "For example, if a document is titled 'Admission notice COMPUTER SCIENCES "
    "aa 2026-27' but describes 'Computer Science - master', return "
    "'Computer Science - master'. Do not invent a cleaner title if the "
    "actual programme title cannot be established from the text. "

    "TUITION: "
    "Extract annual tuition only. Never confuse tuition with application fees, "
    "registration deposits, first instalments, living costs or insurance. "
    "For the applicant from Pakistan, prioritize non-EU international fees. "
    "For UK universities, use the overseas fee, never the home fee, and currency GBP. "
    "If fees depend on nationality, country group, income or scholarship status, "
    "preserve the relevant category and conditions. "
    "If the amount is a range, preserve both minimum and maximum. "
    "If non-EU tuition is to be announced, return null, not zero. "
    "If the university is a public German university with no tuition fees "
    "(tuition-free / nur Semesterbeitrag), set annual_tuition to 0, currency EUR, "
    "and put the exact phrase like 'no tuition fees' or 'tuition-free' in tuition_quote. "
    "For French public universities, official annual registration fees count "
    "as annual tuition when explicitly stated. "

    "DEADLINES: "
    "Prioritize deadlines for non-EU international applicants requiring a visa. "
    "For date ranges, use the closing date. "
    "Do not confuse application deadlines with enrolment, pre-enrolment, "
    "scholarship or document submission deadlines. "
    "Preserve month and year when an exact date is unavailable. "
    "Never invent a date for a future admission cycle. "

    "LANGUAGE: "
    "Extract every mandatory language requirement separately, including "
    "English, Italian, French, German and other languages. "
    "Preserve the exact level, such as B1, B2 or C1, and accepted tests "
    "such as IELTS, TOEFL, DELF, DSH and TestDaF. "
    "Distinguish language of instruction from language admission requirements "
    "and graduation requirements. Do not assume that a programme taught "
    "in English has no local-language admission requirement. "
    "If a local language rule applies only to specific citizenship groups, "
    "exemptions, waivers, or graduation/study-plan completion rather than initial "
    "admission, set priority to 'conditional', NOT 'mandatory'. "
    "If an English test (such as Duolingo, PTE, TOEIC, Linguaskill, or Cambridge) "
    "is only one of several alternative accepted tests, set priority to 'conditional', "
    "NOT 'mandatory'. "

    "ACADEMIC ELIGIBILITY: "
    "Extract required previous degrees, subject areas, minimum CGPA, "
    "ECTS or CFU credit requirements, subject-specific credits, "
    "required courses and equivalent qualification conditions. "
    "Preserve the exact subject, credit amount and applicant category. "

    "OTHER ADMISSION CONDITIONS: "
    "Extract mandatory entrance tests, programming tests, interviews, "
    "GRE, GMAT, work experience and portfolio requirements. "
    "Distinguish mandatory requirements from preferred or conditional qualifications. "

    "SCHOLARSHIPS: "
    "Extract all explicitly mentioned scholarships, including need-based, "
    "merit-based, regional, partial and fully funded opportunities. "
    "Do not report that no scholarships exist merely because no fully funded "
    "scholarship was found. "

    "EVIDENCE: "
    "Return exact supporting quotes copied from the supplied page text "
    "for programme title, tuition, deadline, language and academic requirements. "
    "Never create or paraphrase an evidence quote. "
)

SCHEMA_HINT = """Return these keys:

university_name,
city,
is_official_university_page,
accommodation,

name,
field,
degree_level,
duration_years,
language_of_instruction,

annual_tuition,
tuition_min,
tuition_max,
currency,
tuition_category,
tuition_quote,

application_deadline,
deadline_quote,
intakes,

requirements: list of {
    kind,
    label,
    value,
    numeric_value,
    priority,
    applicant_category,
    evidence_quote
}

Allowed requirement kinds:
min_cgpa,
required_degree,
required_field,
ielts,
toefl,
gre,
gmat,
work_experience,
portfolio,
interview,
other

priority: mandatory, preferred, or conditional.

For requirements:
- Keep each language requirement as a separate item.
- Keep ECTS and CFU requirements as separate items.
- Include required programming languages, tests and interviews.
- Include applicant category when a condition applies only to a specific group.
- Use priority='conditional' for exemptions, waivers, citizenship-specific rules, alternative English tests, or graduation/study-plan requirements.
- Put the exact source wording in evidence_quote.

scholarships: list of {
    name,
    coverage,
    amount_per_year,
    eligibility,
    deadline,
    url
}

Important:
- Applicant nationality: Pakistan (non-EU).
- Prefer non-EU visa applicant deadlines and fee categories.
- annual_tuition is a single amount only when one applicable amount is explicitly stated.
- For a fee range, return tuition_min and tuition_max.
- If non-EU tuition is unpublished, annual_tuition, tuition_min and tuition_max must be null.
- Never treat an application fee or first instalment as annual tuition.
- Distinguish language of instruction, admission language requirements and graduation requirements.
- Include partial and need-based scholarships, not only fully funded ones.
- All evidence quotes must be copied exactly from the supplied text.
"""

SCALARS = (
    "name",
    "field",
    "degree_level",
    "duration_years",
    "annual_tuition",
    "currency",
    "application_deadline",
    "language_of_instruction",
)

_MONTHS = (
    "January|February|March|April|May|June|July|August|"
    "September|October|November|December"
)

_CONDITIONAL_RE = re.compile(
    r"\b(non-?italian|exemption|exempt|waiver|if applicable|unless|optional|"
    r"citizenship|study plan|graduation|mobility|exchange)\b",
    re.I,
)

_ALT_ENGLISH_RE = re.compile(
    r"\b(duolingo|linguaskill|pte|pearson|toeic|cambridge|fce|cae|cpe|"
    r"b2\s*first|english\s+proficiency\s+level)\b",
    re.I,
)

_DEADLINE_BEFORE_LABEL = re.compile(
    rf"(\d{{1,2}}\s+(?:{_MONTHS})(?:\s+20\d{{2}})?)"
    rf"\s*[:\-]?\s*application\s+deadline",
    re.I,
)

_KEY = re.compile(
    r"deadline|apply by|application period|tuition|\bfees?\b|\bEUR\b|€|£|"
    r"non-EU|international (?:students|applicants)|IELTS|TOEFL|\bC?GPA\b|"
    r"scholarship|Pakistan",
    re.I,
)


def _trim(text: str, limit: int) -> str:
    """Keep the beginning and important sections of a page within a character limit."""
    text = re.sub(r"[ \t]+", " ", text or "")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    if len(text) <= limit:
        return text

    out = text[:limit // 4]
    end = len(out)

    for match in _KEY.finditer(text):
        if match.start() < end:
            continue

        start = max(end, match.start() - 200)
        stop = match.start() + 400
        piece = "\n...\n" + text[start:stop]

        if len(out) + len(piece) > limit:
            break

        out += piece
        end = stop

    return out


def _quoted(quote: Any, text: str) -> bool:
    """Check whether the LLM's evidence quote actually appears in the source text."""
    def squash(value: Any) -> str:
        return re.sub(r"\W+", "", str(value or "")).lower()

    q = squash(quote)
    source = squash(text)
    return len(q) > 8 and q in source


def _deadline_passed(raw: str | None) -> bool:
    if not raw:
        return False
    for fmt in ("%Y-%m-%d", "%d %B %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(raw.strip(), fmt).date() < date.today()
        except ValueError:
            continue
    return False


_MONTH_LIST = _MONTHS.lower().split("|")


def _date_supported(value: Any, quote: Any) -> bool:
    """The deadline's day, month and year must appear in its own evidence quote."""
    if not value or not quote:
        return False
    q = str(quote).lower()
    v = str(value).lower().strip()

    iso = re.fullmatch(r"(20\d{2})-(\d{2})-(\d{2})", v)
    if iso:
        year = iso.group(1)
        month = _MONTH_LIST[int(iso.group(2)) - 1]
        day = int(iso.group(3))
    else:
        month = next((m for m in _MONTH_LIST if m in v), None)
        if month is None:
            return False
        year_match = re.search(r"20\d{2}", v)
        year = year_match.group(0) if year_match else None
        day_match = re.search(r"\b(\d{1,2})\b", v)
        day = int(day_match.group(1)) if day_match else None

    if month not in q and month[:3] not in q:
        return False
    if day is not None and not re.search(rf"\b0?{day}\b", q):
        return False
    quote_years = set(re.findall(r"20\d{2}", q))
    if year and quote_years and year not in quote_years:
        return False
    return True


def _amount_supported(value: Any, quote: Any) -> bool:
    """Tuition amount (or tuition-free statement) must be in its own quote."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return False

    q = str(quote or "").lower()

    # Tuition = 0 (Germany public universities, "no tuition fees", "tuition-free")
    if number == 0:
        return bool(re.search(
            r"(no\s+tuition|tuition[- ]?free|free\s+of\s+charge|"
            r"no\s+(?:study\s+)?fees|keine\s+studiengeb|ohne\s+studiengeb|"
            r"semesterbeitrag|semester\s+contribution|€\s*0|eur\s*0|0\s*(?:eur|€))",
            q,
        ))

    num = str(int(number)) if number.is_integer() else str(number)
    q_clean = re.sub(r"(?<=\d)[,.\s\u00a0](?=\d{3}\b)", "", q)
    return re.search(rf"(?<!\d){re.escape(num)}(?!\d)", q_clean) is not None


async def _extract(text: str) -> dict[str, Any] | None:
    user = f"{SCHEMA_HINT}\n\nPAGE TEXT:\n{text}"
    data = await llm.complete_json(SYSTEM, user, max_tokens=2500)
    return data if isinstance(data, dict) else None


def discover_program_llm(
    url: str,
    *,
    name: str | None = None,
    university_id: str | None = None,
    country: str | None = None,
    extra_urls: list[str] | None = None,
) -> dict[str, Any]:
    """Fetch page(s), run deterministic extraction, then improve with the LLM."""
    try:
        text, method = discovery_svc.fetch_text(url)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "error": f"fetch_failed: {type(exc).__name__}: {exc}",
            "url": url,
        }

    main_text = text
    additional_pages: list[tuple[str, str]] = []

    for extra in (extra_urls or [])[:3]:
        try:
            more, _ = discovery_svc.fetch_text(extra)
            if more:
                additional_pages.append((extra, more))
                text += f"\n\n=== ADDITIONAL OFFICIAL PAGE: {extra} ===\n\n{more}"
        except Exception:  # noqa: BLE001
            continue

    llm_parts = ["=== MAIN PAGE ===\n" + _trim(main_text, 7000)]
    for extra_url, more in additional_pages:
        llm_parts.append(
            f"=== ADDITIONAL OFFICIAL PAGE: {extra_url} ===\n" + _trim(more, 2500)
        )

    llm_text = "\n\n".join(llm_parts)[:14000]

    # Deterministic extraction first
    record = discovery_svc.extract_program_record(
        text,
        url,
        name=name,
        university_id=university_id,
        country=country,
    )
    deterministic_record = dict(record)

    llm_used = False
    data: dict[str, Any] | None = None

    if llm.available:
        for attempt in range(2):
            try:
                data = asyncio.run(_extract(llm_text))
            except Exception:  # noqa: BLE001
                data = None

            if data:
                break
            if attempt == 0:
                time.sleep(2)

        if data:
            llm_used = True

            # Scalar fields except tuition/deadline (handled via evidence validation below)
            for key in SCALARS:
                if key in ("annual_tuition", "application_deadline"):
                    continue
                if data.get(key) is not None and not (key == "name" and name):
                    record[key] = data[key]

            if data.get("intakes"):
                record["intakes"] = data["intakes"]

            def _req_supported(r: dict[str, Any], src_text: str) -> bool:
                return _quoted(r.get("evidence_quote"), src_text)

            llm_requirements: list[dict[str, Any]] = []
            seen_reqs: set[tuple[str, str, str]] = set()
            for r in (data.get("requirements") or []):
                if not (isinstance(r, dict) and r.get("kind") and r.get("label") and _req_supported(r, llm_text)):
                    continue
                item = dict(r)
                prio = (item.get("priority") or "mandatory").strip().lower()
                ctx = " ".join(
                    str(x) for x in (
                        item.get("label"),
                        item.get("applicant_category"),
                        item.get("evidence_quote"),
                    ) if x
                )
                if prio == "mandatory" and (
                    _CONDITIONAL_RE.search(ctx)
                    or (item.get("kind") == "other" and _ALT_ENGLISH_RE.search(ctx))
                ):
                    prio = "conditional"
                item["priority"] = prio
                item["verified"] = False
                item["label"] = (
                    f"{item['label']} ({item['applicant_category']})"
                    if item.get("applicant_category") else item["label"]
                )
                dedup_key = (
                    str(item.get("kind") or "").strip().lower(),
                    str(item.get("label") or "").strip().lower(),
                    str(item.get("value") or "").strip().lower(),
                )
                if dedup_key in seen_reqs:
                    continue
                seen_reqs.add(dedup_key)
                llm_requirements.append(item)

            record["requirements"] = llm_requirements or deterministic_record.get("requirements", [])

            record["scholarships"] = [
                s for s in (data.get("scholarships") or [])
                if isinstance(s, dict) and s.get("name")
            ]

            for key in ("university_name", "city", "accommodation"):
                if data.get(key):
                    record[key] = data[key]

            if data.get("is_official_university_page") is not None:
                record["is_official_page"] = bool(data["is_official_university_page"])

            record["source_type"] = "web_extraction_llm"

    # Validate LLM values against exact evidence quotes
    checked = data if llm_used and isinstance(data, dict) else {}

    for key, quote_key in (
        ("annual_tuition", "tuition_quote"),
        ("application_deadline", "deadline_quote"),
    ):
        llm_value = checked.get(key)
        evidence_quote = checked.get(quote_key)

        supported = _quoted(evidence_quote, llm_text)
        if key == "application_deadline":
            supported = supported and _date_supported(llm_value, evidence_quote)
        else:
            supported = supported and _amount_supported(llm_value, evidence_quote)

        if llm_value is not None and supported:
            record[key] = llm_value
        else:
            # No proof: don't fall back to a regex guess when the LLM ran
            record[key] = None if llm_used else deterministic_record.get(key)

    # Range tuition fallback (e.g. 1000-6500 EUR)
    if record.get("annual_tuition") is None and llm_used and isinstance(data, dict):
        tmin, tmax = data.get("tuition_min"), data.get("tuition_max")
        tq = data.get("tuition_quote")
        if tmin is not None and _quoted(tq, llm_text) and _amount_supported(tmin, tq):
            record["annual_tuition"] = tmin
            if tmax is not None and tmax != tmin:
                record["verification_note"] = (
                    (record.get("verification_note") or "")
                    + f" Tuition range: {tmin}-{tmax} {record.get('currency') or 'EUR'}/year."
                ).strip()

    # Currency default if tuition exists
    if record.get("annual_tuition") is not None and not record.get("currency"):
        record["currency"] = "GBP" if ".ac.uk" in url else "EUR"

    # Tuition-free note (0 EUR)
    if record.get("annual_tuition") == 0:
        record["currency"] = record.get("currency") or "EUR"
        record["verification_note"] = (
            (record.get("verification_note") or "")
            + " Tuition-free (EUR 0); semester contribution may still apply."
        ).strip()

    # An EU-only or home fee must not be shown to a non-EU applicant
    cat = str(checked.get("tuition_category") or "").lower()
    if (
        record.get("annual_tuition") is not None
        and re.search(r"\b(eu|eea|efta|home)\b", cat)
        and not re.search(r"non[- ]?(eu|eea|efta)|international|overseas", cat)
    ):
        record["annual_tuition"] = None

    # Drop a deadline that has already passed
    if _deadline_passed(record.get("application_deadline")):
        old = record["application_deadline"]
        record["application_deadline"] = None
        record["verification_note"] = (
            (record.get("verification_note") or "")
            + f" Deadline {old} has already passed; the next date is not published."
        ).strip()

    found = [
        field
        for field in (
            "name",
            "field",
            "degree_level",
            "annual_tuition",
            "application_deadline",
            "intakes",
            "requirements",
            "scholarships",
        )
        if record.get(field) and record.get(field) != "Untitled programme"
    ]

    return {
        "ok": True,
        "url": url,
        "method": method,
        "llm_used": llm_used,
        "record": record,
        "fields_found": found,
        "needs_human_verification": True,
    }