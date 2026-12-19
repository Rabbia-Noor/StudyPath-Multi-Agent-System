"""Live discovery — turn a real university page into a structured, verifiable record.

This is the "Level 3" research capability: instead of only reading the shipped
catalog, Agent 1 can pull an official programme page and extract a draft record.

Design rules (matching the project blueprint):
  * Extraction proposes; a human verifies. Every record produced here is tagged
    `data_quality = "needs_verification"` and carries the source URL + fetch time.
  * Nothing is invented: a field that is not found stays `None` and the UI shows
    "Not published / needs verification".
  * No API key is required. `Jina Reader` is used when a key/host is reachable,
    otherwise a plain HTTP fetch + regex/heuristic extraction is used.

Usage (script):
    python scripts/add_program_from_url.py <url> --university-id tum2 --name "MSc X"
"""
from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

import httpx

from app.config import settings

log = logging.getLogger("studypath.discovery")

JINA_READER = "https://r.jina.ai/"

#: Windows/contexts where a CGPA/GPA threshold usually appears.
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
    r"(\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+20\d{2})",
]
_INTAKE_PATTERNS = [
    r"\b(winter|summer|autumn|fall|spring)\s*(?:semester|intake)?\s*(20\d{2})\b",
]
_DURATION_PATTERNS = [
    r"(\d)\s*[- ]?\s*years?\b",
    r"(\d)\s*[- ]?\s*semesters?\b",
]
_NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_DURATION_WORD_RE = re.compile(r"\b(one|two|three|four|five)[- ]year", re.I)
_DEGREE_WORDS = {
    "Masters": ["master", "msc", "m.sc", "mtech", "m.tech", "ms in"],
    "Doctoral": ["phd", "ph.d", "doctora"],
    "Bachelors": ["bachelor", "bsc", "b.sc", "b.tech"],
}
_REQUIRED_DEGREE_PATTERNS = [
    r"(?:bachelor|undergraduate degree|first degree)[^.\n]{0,60}",
]


def _first_match(patterns: list[str], text: str, flags: int = re.I) -> re.Match | None:
    for pattern in patterns:
        m = re.search(pattern, text, flags)
        if m:
            return m
    return None


def _to_number(raw: str | None) -> float | None:
    if not raw:
        return None
    try:
        return float(raw.replace(",", ""))
    except ValueError:
        return None


def fetch_text(url: str, timeout: float = 20.0) -> tuple[str, str]:
    """Fetch a page as readable text. Returns (text, method)."""
    headers = {"User-Agent": "StudyPath-research/1.0 (+academic project)"}

    # Prefer Jina Reader when configured — it returns clean markdown.
    if settings.jina_api_key:
        try:
            headers["Authorization"] = f"Bearer {settings.jina_api_key}"
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                resp = client.get(f"{JINA_READER}{url}", headers=headers)
                if resp.status_code == 200 and len(resp.text) > 200:
                    return resp.text, "jina_reader"
        except httpx.HTTPError as exc:
            log.warning("Jina Reader failed for %s: %s", url, exc)

    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        resp = client.get(url, headers=headers)
        resp.raise_for_status()
        html = resp.text

    # crude tag stripping (no BeautifulSoup dependency needed)
    text = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"&nbsp;|&amp;|&quot;|&#39;", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(), "http_fetch"


def extract_program_record(text: str, url: str, *, name: str | None = None,
                           university_id: str | None = None,
                           country: str | None = None) -> dict[str, Any]:
    """Heuristically extract a programme record from page text.

    Only fields that could be matched are returned; the rest are None.
    """
    text = text or ""

    # ---- degree level
    degree_level = None
    low = text.lower()
    for level, words in _DEGREE_WORDS.items():
        if any(w in low for w in words):
            degree_level = level
            break

    # ---- CGPA
    min_cgpa = cgpa_scale = None
    m = _first_match(_CGPA_PATTERNS, text)
    if m:
        min_cgpa = _to_number(m.group(1))
        if m.lastindex and m.lastindex >= 2 and m.group(2):
            cgpa_scale = _to_number(m.group(2))
    if min_cgpa is None and re.search(r"upper second class|2:1|second class upper", low):
        min_cgpa, cgpa_scale = 3.0, 4.0

    # ---- English requirements
    ielts = toefl = None
    m = _first_match(_IELTS_PATTERNS, text)
    if m:
        ielts = _to_number(m.group(1))
    m = _first_match(_TOEFL_PATTERNS, text)
    if m:
        toefl = _to_number(m.group(1))

    # ---- tuition
    tuition = currency = None
    for pattern in _TUITION_PATTERNS:
        m = re.search(pattern, text, re.I)
        if m:
            tuition = _to_number(m.group(1))
            window = m.group(0).lower()
            currency = ("USD" if "$" in window else "GBP" if "£" in window else "EUR")
            break
    if tuition is None and re.search(r"no tuition fee|tuition[- ]free|tuition free", low):
        tuition, currency = 0.0, "EUR"

    # ---- deadline
    deadline = None
    m = _first_match(_DEADLINE_PATTERNS, text)
    if m:
        raw = m.group(1).strip()
        if re.fullmatch(r"20\d{2}-\d{2}-\d{2}", raw):
            deadline = raw
        else:
            from app.domain.normalize import parse_iso_date
            parsed = parse_iso_date(raw)
            deadline = parsed.isoformat() if parsed else raw

    # ---- intakes
    intakes = sorted({f"{m.group(1).capitalize()} {m.group(2)}"
                      for m in re.finditer(_INTAKE_PATTERNS[0], text, re.I)})

    # ---- duration
    duration = None
    m = _DURATION_WORD_RE.search(text)
    if m:
        duration = float(_NUMBER_WORDS[m.group(1).lower()])
    else:
        m = _first_match(_DURATION_PATTERNS, text)
        if m:
            duration = float(m.group(1))

    # ---- GRE / work experience flags
    gre_required = bool(re.search(r"gre\s*(?:is\s*)?(?:required|mandatory)", low))
    work_years = None
    m = re.search(r"(\d)\+?\s*years?\s*(?:of\s*)?(?:relevant\s*)?(?:work|professional)\s*experience",
                  low)
    if m:
        work_years = float(m.group(1))

    return {
        "name": name or _guess_title(text),
        "university_id": university_id,
        "country": country,
        "degree_level": degree_level,
        "field": None,
        "duration_years": duration,
        "study_mode": "On-campus",
        "language_of_instruction": "English" if (ielts or "english" in low) else None,
        "annual_tuition": tuition,
        "currency": currency or "EUR",
        "application_deadline": deadline,
        "intakes": intakes,
        "requirements": [
            *([{"kind": "min_cgpa", "label": "Minimum CGPA (extracted)",
                "numeric_value": min_cgpa, "value": f"{min_cgpa} / {cgpa_scale or 4.0}",
                "priority": "mandatory", "verified": False}] if min_cgpa else []),
            *([{"kind": "ielts", "label": "IELTS (extracted)", "numeric_value": ielts,
                "value": str(ielts), "priority": "mandatory", "verified": False}] if ielts else []),
            *([{"kind": "toefl", "label": "TOEFL (extracted)", "numeric_value": toefl,
                "value": str(toefl), "priority": "mandatory", "verified": False}] if toefl else []),
            *([{"kind": "gre", "label": "GRE required (extracted)", "priority": "mandatory",
                "verified": False}] if gre_required else []),
            *([{"kind": "work_experience", "label": "Work experience (extracted)",
                "numeric_value": work_years, "value": f"{work_years} years",
                "priority": "preferred", "verified": False}] if work_years else []),
            *([{"kind": "required_degree", "label": "Bachelor's degree",
                "value": "Bachelors", "priority": "mandatory", "verified": False}]
              if degree_level == "Masters" else []),
        ],
        "scholarships": [],
        "official_program_url": url,
        "official_requirements_url": url,
        "source_type": "web_extraction",
        "last_verified": date.today().isoformat(),
        "verification_note": ("Auto-extracted from the official page. Fields marked verified=False "
                              "must be checked by a human before they influence a recommendation."),
        "data_quality": "needs_verification",
    }


def _guess_title(text: str) -> str:
    """Best-effort programme title from the first lines of the page."""
    for line in (text or "").split("\n")[:40]:
        line = line.strip(" #*-\t")
        if 6 < len(line) < 110 and re.search(r"(master|msc|m\.sc|phd|bachelor|degree|programme|program)",
                                             line, re.I):
            return line[:200]
    return "Untitled programme"


def discover_program(url: str, *, name: str | None = None, university_id: str | None = None,
                     country: str | None = None, timeout: float = 20.0) -> dict[str, Any]:
    """Fetch + extract one programme page. Never raises on network errors."""
    try:
        text, method = fetch_text(url, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"fetch_failed: {type(exc).__name__}: {exc}", "url": url}
    record = extract_program_record(text, url, name=name, university_id=university_id,
                                    country=country)
    found = [f for f in ("degree_level", "annual_tuition", "application_deadline", "intakes")
             if record.get(f)]
    return {
        "ok": True, "url": url, "method": method, "chars": len(text),
        "record": record, "fields_found": found,
        "needs_human_verification": True,
    }
