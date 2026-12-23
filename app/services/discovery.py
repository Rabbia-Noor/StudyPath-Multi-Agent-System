"""Live discovery — turn a real university page into a structured, verifiable record.

Design rules:
- Extraction proposes; a human verifies.
- Nothing is invented: missing fields stay None.
- Official supporting pages can be discovered dynamically using Tavily Search.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

import httpx

from app.config import settings
from app.domain.normalize import parse_iso_date

log = logging.getLogger("studypath.discovery")

JINA_READER = "https://r.jina.ai/"

# CGPA patterns
_CGPA_PATTERNS = [
    r"(?:minimum|min\.?|at least|required)\s*(?:cgpa|gpa)[^\d]{0,20}(\d(?:\.\d{1,2})?)",
    r"(?:cgpa|gpa)[^\d]{0,15}(\d(?:\.\d{1,2})?)\s*(?:/\s*(\d(?:\.\d)?))?",
    r"(\d(?:\.\d{1,2})?)\s*/\s*(4(?:\.0)?|5(?:\.0)?|10(?:\.0)?)\s*(?:cgpa|gpa)",
]

_IELTS_PATTERNS = [
    r"ielts[^\d]{0,30}(\d(?:\.\d)?)",
    r"(\d(?:\.\d)?)[^\d]{0,15}ielts",
]

_TOEFL_PATTERNS = [
    r"toefl[^\d]{0,30}(\d{2,3})",
    r"(\d{2,3})[^\d]{0,15}toefl",
]

_TUITION_PATTERNS = [
    r"(?:tuition|fee)[^.\n]{0,40}?(?:€|eur)\s*([\d,]{3,9})",
    r"(?:tuition|fee)[^.\n]{0,40}?([\d,]{3,9})\s*(?:€|eur|euros?)",
    r"(?:tuition|fee)[^.\n]{0,40}?\$\s*([\d,]{3,9})",
    r"(?:tuition|fee)[^.\n]{0,40}?£\s*([\d,]{3,9})",
]

_DEADLINE_PATTERNS = [
    r"(?:deadline|closing date|apply by)[^.\n]{0,50}?(\d{1,2}\s+\w+\s+20\d{2})",
    r"(?:deadline|closing date|apply by)[^.\n]{0,50}?(20\d{2}-\d{2}-\d{2})",
]

_INTAKE_PATTERNS = [
    r"\b(winter|summer|autumn|fall|spring)\s*(?:semester|intake)?\s*(20\d{2})\b",
]

_DURATION_PATTERNS = [
    r"(\d)\s*[- ]?\s*years?\b",
    r"(\d)\s*[- ]?\s*semesters?\b",
]

_NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
}

_DURATION_WORD_RE = re.compile(r"\b(one|two|three|four|five)[- ]year", re.I)

_DEGREE_WORDS = {
    "Masters": ["master", "msc", "m.sc", "mtech", "m.tech", "ms in"],
    "Doctoral": ["phd", "ph.d", "doctora"],
    "Bachelors": ["bachelor", "bsc", "b.sc", "b.tech"],
}

_REQUIRED_DEGREE_PATTERNS = [
    r"(?:bachelor|undergraduate degree|first degree)[^.\n]{0,60}",
]

_FIELD_KEYWORDS = [
    ("Computer Science", r"computer science|computing|informatics"),
    ("Data Science", r"data science|data analytics|machine learning"),
    ("Electrical Engineering", r"electrical engineering|electronics"),
    ("Mechanical Engineering", r"mechanical engineering"),
    ("Business Administration", r"business administration|mba"),
    ("Economics", r"economics"),
    ("Law", r"\blaw\b|llm|legal studies"),
    ("Medicine", r"medicine|medical"),
]

# CEFR language proficiency patterns.
# These identify a stated language level, not an invented IELTS equivalent.
_CEFR_PATTERNS = [
    r"(?:at least|minimum|min\.?|level of|proficiency of|proficiency at)"
    r"\s*(A1|A2|B1|B2|C1|C2)\b",
    r"\b(A1|A2|B1|B2|C1|C2)\b"
    r"[^.\n]{0,100}"
    r"(?:CEFR|Common European Framework)",
    r"(?:CEFR|Common European Framework)"
    r"[^.\n]{0,100}"
    r"\b(A1|A2|B1|B2|C1|C2)\b",
]

# Detect applicant-category-specific tuition statements.
_NON_EU_TERMS = r"non[- ]?EU|non[- ]?EEA|non[- ]?EFTA|overseas|international (?:students|applicants|fees?)"
_EU_TERMS = r"\bEU\b|EEA|EFTA|European Union"

_ANNOUNCED_LATER_TERMS = (
    r"to be announced|will be announced|not yet announced|"
    r"not available yet|not published|not determined|"
    r"will be published|pending announcement"
)

_TRUSTED = (
    "ac.uk", "tum.de", "rwth-aachen.de", "daad.de",
    "polimi.it", "unibo.it", "uniroma1.it", "universitaly.it",
    ".edu", ".de", ".fr", ".it", ".nl", ".se", ".fi", ".pl", ".es", ".at", ".be", ".ch", ".ie",
)


def _first_match(
    patterns: list[str],
    text: str,
    flags: int = re.I,
) -> re.Match | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags)
        if match:
            return match
    return None


def _to_number(raw: str | None) -> float | None:
    if not raw:
        return None

    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def _extract_tuition(text: str) -> tuple[float | None, str | None]:
    """Extract tuition for non-EU applicants using category-specific lines."""
    m = re.search(rf"(?:{_NON_EU_TERMS})[^£€]{{0,80}}([£€])\s*(\d[\d,]{{2,8}})", text, re.I)
    if m and re.search(r"tuition|fee", m.group(0), re.I):
        return _to_number(m[2]), "GBP" if m[1] == "£" else "EUR"

    lines = [line.strip() for line in text.splitlines() if line.strip()]

    has_eu_category = bool(re.search(_EU_TERMS, text, re.I))
    has_non_eu_category = bool(re.search(_NON_EU_TERMS, text, re.I))

    if has_eu_category and has_non_eu_category:
        for i, line in enumerate(lines):
            if re.search(_NON_EU_TERMS, line, re.I):
                section = " ".join(lines[i:i + 2])
                section_low = section.lower()

                if re.search(
                    r"to\s+be\s+announced|will\s+be\s+announced|"
                    r"not\s+yet\s+announced|not\s+available|"
                    r"to\s+be\s+determined|\btba\b",
                    section_low,
                ):
                    return None, None

                if re.search(
                    r"no tuition fee|tuition[- ]free|free of tuition",
                    section_low,
                ):
                    return 0.0, "EUR"

                for pattern in _TUITION_PATTERNS:
                    match = re.search(pattern, section, re.I)
                    if match:
                        value = _to_number(match.group(1))
                        window = match.group(0)
                        currency = (
                            "USD" if "$" in window
                            else "GBP" if "£" in window
                            else "EUR"
                        )
                        return value, currency

        return None, None

    for pattern in _TUITION_PATTERNS:
        match = re.search(pattern, text, re.I)
        if match:
            value = _to_number(match.group(1))
            window = match.group(0)
            currency = (
                "USD" if "$" in window
                else "GBP" if "£" in window
                else "EUR"
            )
            return value, currency

    if re.search(r"no tuition fee|tuition[- ]free|tuition free", text, re.I):
        return 0.0, "EUR"

    return None, None


def fetch_text(
    url: str,
    timeout: float = 30.0,
) -> tuple[str, str]:
    """Fetch a page or PDF as readable text. Returns (text, method)."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
        )
    }

    text = ""
    error = None
    is_pdf = False

    try:
        resp = httpx.get(
            url,
            headers=headers,
            timeout=timeout,
            follow_redirects=True,
        )
        resp.raise_for_status()

        content_type = resp.headers.get("content-type", "").lower()

        is_pdf = (
            "application/pdf" in content_type
            or resp.content.startswith(b"%PDF")
            or url.lower().split("?")[0].endswith(".pdf")
        )

        if not is_pdf:
            text = re.sub(
                r"<script.*?</script>|<style.*?</style>",
                " ",
                resp.text,
                flags=re.S | re.I,
            )
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(
                r"&nbsp;|&amp;|&quot;|&#39;|&ndash;|&mdash;",
                " ",
                text,
            )
            text = re.sub(r"[ \t]+", " ", text)
            text = re.sub(r"\n\s*\n+", "\n\n", text).strip()

    except httpx.HTTPError as exc:
        error = exc

    if (is_pdf or len(text) < 2000) and settings.tavily_api_key:
        try:
            response = httpx.post(
                "https://api.tavily.com/extract",
                headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
                json={"urls": [url], "extract_depth": "advanced"},
                timeout=60.0,
            )
            response.raise_for_status()
            found = response.json().get("results") or []
            raw = found[0].get("raw_content") or "" if found else ""
            if raw.strip() and (is_pdf or len(raw) > len(text)):
                return raw, "tavily_extract"
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("Tavily extract failed for %s: %s", url, exc)

    if not text and error:
        raise error

    if is_pdf and not text:
        raise ValueError(
            f"PDF extraction failed for {url}. "
            "Tavily did not return readable text."
        )

    return text, "http_fetch"


def search_official_pages(
    query: str,
    domain: str,
    max_results: int = 8,
) -> list[dict[str, Any]]:
    """Search for relevant pages restricted to an official university domain."""
    if not settings.tavily_api_key:
        log.warning("Tavily API key is unavailable.")
        return []

    try:
        response = httpx.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {settings.tavily_api_key}"},
            json={
                "query": query,
                "search_depth": "advanced",
                "include_domains": [domain],
                "max_results": max_results,
            },
            timeout=60.0,
        )
        response.raise_for_status()
        results = response.json().get("results") or []
        return [
            {
                "title": item.get("title"),
                "url": item.get("url"),
                "content": item.get("content"),
            }
            for item in results
            if item.get("url")
        ]
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("Official university search failed for %s: %s", domain, exc)
        return []


def extract_program_record(
    text: str,
    url: str,
    *,
    name: str | None = None,
    university_id: str | None = None,
    country: str | None = None,
) -> dict[str, Any]:
    """Heuristically extract a programme record from page text."""
    text = text or ""
    low = text.lower()

    degree_level = None
    for level, words in _DEGREE_WORDS.items():
        if any(word in low for word in words):
            degree_level = level
            break

    min_cgpa = cgpa_scale = None
    match = _first_match(_CGPA_PATTERNS, text)
    if match:
        min_cgpa = _to_number(match.group(1))
        if match.lastindex and match.lastindex >= 2 and match.group(2):
            cgpa_scale = _to_number(match.group(2))

    if min_cgpa is None and re.search(r"upper second class|2:1|second class upper", low):
        min_cgpa, cgpa_scale = 3.0, 4.0

    ielts = toefl = None
    match = _first_match(_IELTS_PATTERNS, text)
    if match:
        ielts = _to_number(match.group(1))

    match = _first_match(_TOEFL_PATTERNS, text)
    if match:
        toefl = _to_number(match.group(1))

    cefr_level = None
    english_context = re.search(
        r"english|language proficiency|proficiency in english|"
        r"document confirming proficiency",
        low,
    )
    if english_context:
        for pattern in _CEFR_PATTERNS:
            match = re.search(pattern, text, re.I)
            if match:
                cefr_level = match.group(1).upper()
                break

    tuition, currency = _extract_tuition(text)

    deadline = None
    match = _first_match(_DEADLINE_PATTERNS, text)
    if match:
        raw = match.group(1).strip()
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", raw):
            deadline = raw
        else:
            parsed = parse_iso_date(raw)
            deadline = parsed.isoformat() if parsed else raw

    if not deadline:
        dates = [
            parse_iso_date(m[1])
            for p in _DEADLINE_PATTERNS
            for m in re.finditer(p, text, re.I)
        ]
        future = [d for d in dates if d and d >= date.today()]
        if future:
            deadline = min(future).isoformat()

    intakes = sorted({
        f"{match.group(1).capitalize()} {match.group(2)}"
        for match in re.finditer(_INTAKE_PATTERNS[0], text, re.I)
    })

    duration = None
    match = _DURATION_WORD_RE.search(text)
    if match:
        duration = float(_NUMBER_WORDS[match.group(1).lower()])
    else:
        match = _first_match(_DURATION_PATTERNS, text)
        if match:
            duration = float(match.group(1))

    gre_required = bool(re.search(r"gre\s*(?:is\s*)?(?:required|mandatory)", low))

    work_years = None
    match = re.search(
        r"(\d)\+?\s*years?\s*(?:of\s*)?(?:relevant\s*)?"
        r"(?:work|professional)\s*experience",
        low,
    )
    if match:
        work_years = float(match.group(1))

    field = None
    for label, pattern in _FIELD_KEYWORDS:
        if re.search(pattern, low):
            field = label
            break

    requirements: list[dict[str, Any]] = []
    if ielts:
        requirements.append({
            "kind": "ielts",
            "label": "IELTS (extracted)",
            "numeric_value": ielts,
            "value": str(ielts),
            "priority": "mandatory",
            "verified": False,
        })
    if toefl:
        requirements.append({
            "kind": "toefl",
            "label": "TOEFL (extracted)",
            "numeric_value": toefl,
            "value": str(toefl),
            "priority": "mandatory",
            "verified": False,
        })
    if cefr_level:
        requirements.append({
            "kind": "other",
            "label": "English language proficiency",
            "value": cefr_level,
            "priority": "conditional",
            "verified": False,
        })
    if gre_required:
        requirements.append({
            "kind": "gre",
            "label": "GRE required (extracted)",
            "priority": "mandatory",
            "verified": False,
        })
    if work_years:
        requirements.append({
            "kind": "work_experience",
            "label": "Work experience (extracted)",
            "numeric_value": work_years,
            "value": f"{work_years} years",
            "priority": "preferred",
            "verified": False,
        })
    if min_cgpa:
        requirements.append({
            "kind": "min_cgpa",
            "label": "Minimum CGPA (extracted)",
            "numeric_value": min_cgpa,
            "value": f"{min_cgpa}/{cgpa_scale}" if cgpa_scale else str(min_cgpa),
            "priority": "mandatory",
            "verified": False,
        })

    seen: set[tuple[str, str, str]] = set()
    deduped: list[dict[str, Any]] = []
    for req in requirements:
        key = (
            str(req.get("kind") or "").lower(),
            str(req.get("label") or "").lower(),
            str(req.get("value") or "").lower(),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(req)

    return {
        "name": name or _guess_title(text),
        "university_id": university_id,
        "country": country,
        "degree_level": degree_level,
        "field": field,
        "duration_years": duration,
        "study_mode": None,
        "language_of_instruction": None,
        "annual_tuition": tuition,
        "currency": currency,
        "application_deadline": deadline,
        "intakes": intakes,
        "requirements": deduped,
        "scholarships": [],
        "official_program_url": url,
        "official_requirements_url": url,
        "source_type": "web_extraction",
        "last_verified": date.today().isoformat(),
        "verification_note": (
            "Auto-extracted from the source page. Fields marked "
            "verified=False must be checked by a human before they "
            "influence a recommendation."
        ),
        "data_quality": "needs_verification",
    }


def _guess_title(text: str) -> str:
    """Best-effort programme title from the page text."""
    text = (text or "").strip()
    if not text:
        return "Untitled programme"

    head = text[:2000]
    match = re.search(
        r"((?:Master|MSc|M\.Sc|MBA|PhD|Ph\.D|Bachelor|BSc|B\.Sc|Doctora)[^.\n]{0,80})",
        head,
        re.I,
    )
    if match:
        title = match.group(1).strip(" -–—|:*#")
        if 6 < len(title) < 200:
            return title[:200]

    for chunk in re.split(r"(?<=[.!?])\s+|\s{2,}", head):
        chunk = chunk.strip(" #*-\t")
        if 6 < len(chunk) < 110 and re.search(
            r"(master|msc|phd|bachelor|degree|programme|program)",
            chunk,
            re.I,
        ):
            return chunk[:200]

    return "Untitled programme"


def discover_program(
    url: str,
    *,
    name: str | None = None,
    university_id: str | None = None,
    country: str | None = None,
    timeout: float = 20.0,
) -> dict[str, Any]:
    """Fetch + extract one programme page. Never raises on network errors."""
    host = (httpx.URL(url).host or "").lower()
    if not any(host == d or host.endswith(d if d.startswith(".") else "." + d) for d in _TRUSTED):
        return {"ok": False, "error": "untrusted_source", "url": url}

    try:
        text, method = fetch_text(url, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return {
            "ok": False,
            "error": f"fetch_failed: {type(exc).__name__}: {exc}",
            "url": url,
        }

    record = extract_program_record(
        text,
        url,
        name=name,
        university_id=university_id,
        country=country,
    )

    found = [
        field
        for field in (
            "degree_level",
            "annual_tuition",
            "application_deadline",
            "intakes",
            "requirements",
        )
        if record.get(field)
    ]

    return {
        "ok": True,
        "url": url,
        "method": method,
        "chars": len(text),
        "record": record,
        "fields_found": found,
        "needs_human_verification": True,
    }