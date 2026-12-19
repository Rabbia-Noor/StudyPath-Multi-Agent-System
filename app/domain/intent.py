"""Deterministic free-text intent parser.

The custom prompt is OPTIONAL. When the student writes one, this module turns it
into structured overrides and — importantly — detects CONFLICTS with the saved
profile so the system can ask which value to use instead of silently choosing.

Examples handled:
  "MS in CS in Germany or Italy, budget €7,000, prefer public universities with scholarships, Fall 2027"
  "fully funded PhD in AI, no IELTS yet, want to stay in Europe"
"""
from __future__ import annotations

import re
from typing import Any

from app.domain.normalize import CURRENCY_SYMBOLS, degree_level

COUNTRIES = [
    "Germany", "Italy", "Poland", "Hungary", "Czechia", "Czech Republic", "Netherlands", "Sweden",
    "Finland", "Norway", "Denmark", "Austria", "Belgium", "Spain", "Portugal", "France", "Ireland",
    "Switzerland", "United Kingdom", "UK", "United States", "USA", "US", "Canada", "Australia",
    "Türkiye", "Turkey", "UAE", "Dubai", "China", "Japan", "South Korea", "Malaysia",
    "Saudi Arabia", "New Zealand", "Estonia", "Lithuania", "Latvia", "Romania", "Bulgaria",
    "Slovakia", "Slovenia", "Croatia", "Greece", "Luxembourg", "Iceland",
]
_COUNTRY_CANON = {
    "uk": "United Kingdom", "usa": "United States", "us": "United States",
    "czech republic": "Czechia", "uae": "UAE", "dubai": "UAE",
    "turkiye": "Türkiye", "türkiye": "Türkiye", "turkey": "Türkiye",
    "south korea": "South Korea", "new zealand": "New Zealand",
}

FIELD_KEYWORDS = {
    "Computer Science": ["computer science", "computing", "cs "],
    "Artificial Intelligence": ["artificial intelligence", " ai ", " ai,", " ai.", "machine learning", "deep learning", "data science", "data analytics"],
    "Software Engineering": ["software engineering", "software"],
    "Cybersecurity": ["cybersecurity", "cyber security", "information security"],
    "Electrical Engineering": ["electrical engineering", "electronics"],
    "Mechanical Engineering": ["mechanical engineering"],
    "Civil Engineering": ["civil engineering"],
    "Business Administration": ["business administration", "mba", "management", "business"],
    "Economics": ["economics", "econometrics"],
    "Finance": ["finance", "financial"],
    "Public Health": ["public health", "epidemiology"],
    "Biotechnology": ["biotechnology", "bioinformatics", "biology", "biomedical"],
    "Renewable Energy": ["renewable energy", "energy engineering", "sustainable energy"],
    "Psychology": ["psychology"],
    "Architecture": ["architecture", "urban planning"],
    "Law": ["law", "llm in law", "legal"],
    "Education": ["education", "teaching"],
    "Mathematics": ["mathematics", "applied math", "statistics"],
    "Physics": ["physics"],
    "Chemistry": ["chemistry", "chemical engineering"],
}

_INTAKE_RE = re.compile(r"\b(fall|autumn|spring|winter|summer)\s*(20\d{2})?\b", re.I)
_BUDGET_RE = re.compile(
    r"(?:budget|afford|tuition|fees?|spend|max(?:imum)?|up to|around|under|below|less than|within)"
    r"[^.\n]{0,40}?"
    r"(?:(€|eur|euros?|\$|usd|dollars?|£|gbp|pounds?|pkr|rs\.?|inr|₹)\s*([\d,]{3,9})"
    r"|([\d,]{3,9})\s*(€|eur|euros?|\$|usd|dollars?|£|gbp|pounds?|pkr|rs\.?|inr|₹))",
    re.I,
)
_FREE_TUITION = ["no tuition", "zero tuition", "free tuition", "tuition-free", "tuition free",
                 "low tuition", "public universit", "no tuition fee"]
_SCHOLARSHIP_FULL = ["fully funded", "full scholarship", "full funding", "full tuition",
                     "scholarship", "scholarships", "funding", "funded", "financial aid"]
_SCHOLARSHIP_PARTIAL = ["partial scholarship", "partial funding", "some funding"]
_NO_ENGLISH_READY = ["no ielts", "without ielts", "ielts not taken", "havent taken ielts",
                     "haven't taken ielts", "no english test", "not taken ielts"]
_EUROPE_HINTS = ["europe", "eu ", "european union", "schengen"]
_CURRENCY_MAP = {"€": "EUR", "eur": "EUR", "euro": "EUR", "euros": "EUR", "$": "USD", "usd": "USD",
                 "dollar": "USD", "dollars": "USD", "£": "GBP", "gbp": "GBP", "pound": "GBP",
                 "pounds": "GBP", "pkr": "PKR", "rs": "PKR", "rs.": "PKR", "inr": "INR", "₹": "INR"}


def _currency_of(token: str) -> str:
    return _CURRENCY_MAP.get(token.strip().lower(), "EUR")


def _parse_budget(text: str) -> tuple[float | None, str | None]:
    m = _BUDGET_RE.search(text)
    if not m:
        return None, None
    if m.group(2):
        cur, raw = m.group(1), m.group(2)
    else:
        raw, cur = m.group(3), m.group(4)
    try:
        amount = float(raw.replace(",", ""))
    except ValueError:
        return None, None
    return amount, _currency_of(cur)


def _parse_countries(text: str) -> list[str]:
    low = " " + text.lower() + " "
    found: list[str] = []
    for c in COUNTRIES:
        if re.search(rf"(?<![a-z]){re.escape(c.lower())}(?![a-z])", low):
            canon = _COUNTRY_CANON.get(c.lower(), c)
            if canon not in found:
                found.append(canon)
    # "US" is too noisy: only accept if it was capitalised in the original text
    if "United States" in found and not re.search(r"\b(USA|U\.S\.|United States|America)\b", text):
        found.remove("United States")
    if any(hint in low for hint in _EUROPE_HINTS) and not found:
        found = ["Germany", "Italy", "Poland", "Netherlands", "Sweden", "Finland", "Austria",
                 "Portugal", "Czechia", "Hungary"]
    return found


def _parse_field(text: str) -> str | None:
    low = " " + text.lower() + " "
    best, best_pos = None, 10**6
    for field, keys in FIELD_KEYWORDS.items():
        for k in keys:
            pos = low.find(k)
            if pos != -1 and pos < best_pos:
                best, best_pos = field, pos
    return best


def _parse_degree(text: str) -> str | None:
    low = text.lower()
    if re.search(r"\bph\.?d\b|doctora", low):
        return "Doctoral"
    if re.search(r"\b(mba)\b", low):
        return "Masters"
    if re.search(r"\b(ms|msc|m\.sc|mtech|master'?s?|postgraduate)\b", low):
        return "Masters"
    if re.search(r"\b(bs|bsc|bachelor'?s?|undergraduate)\b", low):
        return "Bachelors"
    return None


def parse_intent(text: str | None, profile: dict[str, Any] | None = None,
                 prefs: dict[str, Any] | None = None) -> dict[str, Any]:
    """Return {intent, conflicts, clarifications}. Pure function, no I/O."""
    profile = profile or {}
    prefs = prefs or {}
    intent: dict[str, Any] = {
        "has_custom_instructions": bool(text and text.strip()),
        "countries": [], "degree": None, "field": None,
        "budget": None, "currency": None, "intake": None,
        "scholarship_need": None, "prefers_public": False,
        "english_test_pending": False, "free_text_topics": [],
    }
    conflicts: list[dict[str, Any]] = []
    clarifications: list[str] = []

    if not text or not text.strip():
        return {"intent": intent, "conflicts": conflicts, "clarifications": clarifications}

    low = text.lower()

    intent["countries"] = _parse_countries(text)
    intent["degree"] = _parse_degree(text)
    intent["field"] = _parse_field(text)
    intent["budget"], intent["currency"] = _parse_budget(text)

    m = _INTAKE_RE.search(text)
    if m:
        intent["intake"] = " ".join(p for p in (m.group(1).capitalize(), m.group(2)) if p)

    if any(k in low for k in _SCHOLARSHIP_FULL):
        intent["scholarship_need"] = "Fully funded preferred"
    if any(k in low for k in _SCHOLARSHIP_PARTIAL):
        intent["scholarship_need"] = "Partial scholarship acceptable"
    if any(k in low for k in _FREE_TUITION):
        intent["prefers_public"] = True
    if any(k in low for k in _NO_ENGLISH_READY):
        intent["english_test_pending"] = True

    # ---- conflict detection against the saved profile ----
    p_budget = prefs.get("tuition_budget_annual")
    p_cur = prefs.get("currency") or "EUR"
    if intent["budget"] is not None and p_budget is not None:
        from app.domain.normalize import convert
        requested_in_profile_cur = convert(intent["budget"], intent["currency"], p_cur) or intent["budget"]
        if abs(requested_in_profile_cur - p_budget) > max(1.0, 0.05 * (p_budget or 1)):
            direction = "higher" if requested_in_profile_cur > p_budget else "lower"
            conflicts.append({
                "field": "tuition_budget_annual",
                "profile_value": f"{p_cur} {p_budget:,.0f}",
                "prompt_value": f"{intent['currency']} {intent['budget']:,.0f}",
                "message": (f"Your saved profile budget is {p_cur} {p_budget:,.0f}/year, but your instructions "
                            f"imply {intent['currency']} {intent['budget']:,.0f}/year ({direction})."),
                "resolution": "prompt_wins",
            })
            clarifications.append(
                f"Budget conflict: profile says {p_cur} {p_budget:,.0f}, instructions say "
                f"{intent['currency']} {intent['budget']:,.0f}. This search uses the instructions value; "
                "you can accept that or edit your profile."
            )

    p_countries = prefs.get("preferred_countries") or []
    if intent["countries"] and p_countries:
        overlap = {c.lower() for c in intent["countries"]} & {c.lower() for c in p_countries}
        if not overlap:
            conflicts.append({
                "field": "preferred_countries",
                "profile_value": ", ".join(p_countries),
                "prompt_value": ", ".join(intent["countries"]),
                "message": (f"Your profile prefers {', '.join(p_countries)}, but your instructions mention "
                            f"{', '.join(intent['countries'])}."),
                "resolution": "prompt_wins",
            })
            clarifications.append(
                f"Country conflict: profile prefers {', '.join(p_countries)}; instructions mention "
                f"{', '.join(intent['countries'])}. This search uses the instructions."
            )

    if intent["degree"]:
        p_deg = (prefs.get("desired_degree") or profile.get("degree") or "")
        p_level = degree_level(p_deg) or p_deg
        if p_level and intent["degree"].lower() not in p_level.lower():
            conflicts.append({
                "field": "desired_degree",
                "profile_value": p_deg,
                "prompt_value": intent["degree"],
                "message": f"Your profile targets {p_deg}, but your instructions ask for {intent['degree']}.",
                "resolution": "prompt_wins",
            })

    if intent["field"]:
        p_field = prefs.get("desired_field") or profile.get("major") or ""
        from app.domain.normalize import text_similarity
        if p_field and text_similarity(intent["field"], p_field) < 0.35:
            conflicts.append({
                "field": "desired_field",
                "profile_value": p_field,
                "prompt_value": intent["field"],
                "message": (f"Your profile field is “{p_field}”, but your instructions focus on "
                            f"“{intent['field']}”."),
                "resolution": "prompt_wins",
            })

    if intent["english_test_pending"] and profile.get("ielts"):
        clarifications.append(
            f"Your instructions mention no IELTS yet, but your profile lists IELTS {profile['ielts']}. "
            "The profile score is used; update your instructions if that is out of date."
        )

    if intent["prefers_public"]:
        clarifications.append(
            "You prefer public / low-tuition universities — public institutions are prioritised in ranking.")

    return {"intent": intent, "conflicts": conflicts, "clarifications": clarifications}


def merge_preferences(prefs: dict[str, Any], intent: dict[str, Any],
                      overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Effective preferences for one search: profile < prompt < explicit UI overrides."""
    overrides = {k: v for k, v in (overrides or {}).items() if v not in (None, "", [])}
    eff = {
        "preferred_countries": prefs.get("preferred_countries") or [],
        "desired_degree": prefs.get("desired_degree"),
        "desired_field": prefs.get("desired_field"),
        "preferred_intake": prefs.get("preferred_intake"),
        "tuition_budget_annual": prefs.get("tuition_budget_annual"),
        "currency": prefs.get("currency") or "EUR",
        "living_budget_annual": prefs.get("living_budget_annual"),
        "scholarship_preference": prefs.get("scholarship_preference") or "Any available funding",
        "needs_funding": bool(prefs.get("needs_funding")),
        "study_mode": prefs.get("study_mode"),
    }

    if intent.get("countries"):
        eff["preferred_countries"] = intent["countries"]
    if intent.get("degree"):
        eff["desired_degree"] = intent["degree"]
    if intent.get("field"):
        eff["desired_field"] = intent["field"]
    if intent.get("intake"):
        eff["preferred_intake"] = intent["intake"]
    if intent.get("budget") is not None:
        eff["tuition_budget_annual"] = intent["budget"]
        eff["currency"] = intent["currency"] or eff["currency"]
    if intent.get("scholarship_need"):
        eff["scholarship_preference"] = intent["scholarship_need"]
        eff["needs_funding"] = "fully" in intent["scholarship_need"].lower()
    if intent.get("prefers_public"):
        eff["prefers_public"] = True

    if "override_countries" in overrides:
        eff["preferred_countries"] = overrides["override_countries"]
    if "override_budget" in overrides:
        eff["tuition_budget_annual"] = overrides["override_budget"]
    if overrides.get("override_currency"):
        eff["currency"] = overrides["override_currency"]
    if "override_field" in overrides:
        eff["desired_field"] = overrides["override_field"]
    if "override_degree" in overrides:
        eff["desired_degree"] = overrides["override_degree"]

    return eff
