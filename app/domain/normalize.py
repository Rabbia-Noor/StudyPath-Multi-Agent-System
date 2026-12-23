"""Normalisation helpers: CGPA scales, degrees, currency, text similarity.

Everything in this module is pure Python, deterministic and unit-testable.
The LLM never decides these values.
"""
from __future__ import annotations

import math
import re
import unicodedata

# --------------------------------------------------------------------------- CGPA

#: Approximate percentage -> 4.0 GPA bands (used only when a student reports %).
_PERCENT_TO_GPA_4 = [
    (90, 4.0),
    (85, 3.9),
    (80, 3.7),
    (75, 3.3),
    (70, 3.0),
    (65, 2.7),
    (60, 2.3),
    (55, 2.0),
    (50, 1.7),
    (0, 1.0),
]

SUPPORTED_SCALES = (4.0, 5.0, 10.0, 100.0)


def _finite_float(value: float | int | str | None) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def to_gpa4(value: float | None, scale: float | None = 4.0) -> float | None:
    """Convert a CGPA/percentage on `scale` to an approximate 4.0-scale GPA.

    This is a *comparison* normalisation for matching, not an official
    credential evaluation. Results are flagged as approximate in explanations.
    """
    val = _finite_float(value)
    sc = _finite_float(scale)
    if val is None or sc is None or sc <= 0:
        return None

    if abs(sc - 4.0) < 1e-6:
        return round(min(val, 4.0), 2)
    if abs(sc - 5.0) < 1e-6:
        return round(min(val / 5.0 * 4.0, 4.0), 2)
    if abs(sc - 10.0) < 1e-6:
        return round(min(val / 10.0 * 4.0, 4.0), 2)
    if abs(sc - 100.0) < 1e-6:
        for threshold, gpa in _PERCENT_TO_GPA_4:
            if val >= threshold:
                return gpa
        return 1.0
    # unknown scale -> linear, safest reasonable assumption
    return round(min(val / sc * 4.0, 4.0), 2)


def parse_scale(text: str | None, default: float = 4.0) -> float:
    """Extract a scale from free text such as "3.0 / 4.0" or "70%". """
    if not text:
        return default
    m = re.search(r"(?:/\s*|on\s+(?:a\s+)?)(\d+(?:\.\d+)?)\s*(?:scale|gpa|point)?", text, re.I)
    if m:
        val = _finite_float(m.group(1))
        if val is not None and any(abs(val - s) < 1e-6 for s in SUPPORTED_SCALES):
            return val
    if "%" in text:
        return 100.0
    return default


# --------------------------------------------------------------------------- degree

_DEGREE_LEVELS = {
    "bachelors": ["bs", "bsc", "b.sc", "be", "b.e", "b.tech", "btech", "ba", "b.a", "bca", "bba",
                  "bachelor", "bachelors", "bachelor's", "undergraduate"],
    "masters": ["ms", "msc", "m.sc", "mtech", "m.tech", "me", "m.e", "ma", "m.a", "mba", "mca",
                "master", "masters", "master's", "postgraduate", "msc.", "ms."],
    "doctoral": ["phd", "ph.d", "doctorate", "doctoral", "dphil", "mphil"],
}

_DEGREE_ALIASES = {
    "bs": "Bachelors", "bsc": "Bachelors", "b.sc": "Bachelors", "be": "Bachelors", "b.e": "Bachelors",
    "b.tech": "Bachelors", "btech": "Bachelors", "ba": "Bachelors", "bachelor": "Bachelors",
    "bachelors": "Bachelors", "bachelor's": "Bachelors",
    "ms": "Masters", "msc": "Masters", "m.sc": "Masters", "mtech": "Masters", "m.tech": "Masters",
    "mba": "Masters", "ma": "Masters", "master": "Masters", "masters": "Masters", "master's": "Masters",
    "phd": "Doctoral", "ph.d": "Doctoral", "doctorate": "Doctoral", "doctoral": "Doctoral",
}


def degree_level(degree: str | None) -> str | None:
    """Map any degree string to Bachelors / Masters / Doctoral."""
    if not degree:
        return None
    key = degree.strip().lower().rstrip(".")
    if key in _DEGREE_ALIASES:
        return _DEGREE_ALIASES[key]
    for level, tokens in _DEGREE_LEVELS.items():
        for tok in tokens:
            pat = r"(?<!\w)" + re.escape(tok.rstrip(".")) + r"(?!\w)"
            if re.search(pat, key):
                return level.capitalize()
    return None


# --------------------------------------------------------------------------- text

_STOPWORDS = {"of", "and", "the", "in", "for", "a", "an", "to", "with", "on", "at", "science",
              "sciences", "studies", "programme", "program", "degree", "master", "masters", "msc", "ms"}


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    raw = re.findall(r"[a-z0-9+#]+", text)
    return {t for t in raw if t and t not in _STOPWORDS}


def text_similarity(a: str | None, b: str | None) -> float:
    """Jaccard-ish similarity with substring credit. 0..1."""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    if ta == tb:
        return 1.0
    inter = ta & tb
    union = ta | tb
    base = len(inter) / len(union)
    na = "".join(sorted(ta))
    nb = "".join(sorted(tb))
    if na in nb or nb in na:
        base = max(base, 0.75)
    return round(base, 3)


def field_match(student_field: str | None, accepted_fields: list[str] | str | None) -> tuple[bool | None, float]:
    """Does the student's major satisfy an accepted-field list?

    Returns (match, confidence). `match=None` when we cannot tell.
    """
    if not student_field:
        return None, 0.0
    if not accepted_fields:
        return None, 0.0
    if isinstance(accepted_fields, str):
        accepted_fields = [p.strip() for p in re.split(r"[,;/]| or ", accepted_fields) if p.strip()]
    best = 0.0
    for candidate in accepted_fields:
        sim = text_similarity(student_field, candidate)
        best = max(best, sim)
        if _tokens(student_field) and _tokens(student_field) <= _tokens(candidate):
            best = max(best, 0.95)
    if best >= 0.6:
        return True, best
    if best >= 0.3:
        return None, best
    return False, best


# --------------------------------------------------------------------------- currency

#: Indicative rates to EUR. Used ONLY for budget comparison, not for quoting.
EUR_RATES = {
    "EUR": 1.0, "USD": 0.92, "GBP": 1.17, "PKR": 0.0033, "INR": 0.011,
    "CAD": 0.67, "AUD": 0.61, "SEK": 0.087, "NOK": 0.086, "DKK": 0.134,
    "CHF": 1.05, "JPY": 0.0061, "CNY": 0.13, "SGD": 0.69, "AED": 0.25,
    "TRY": 0.027, "HUF": 0.0026, "PLN": 0.23, "CZK": 0.04,
}
CURRENCY_SYMBOLS = {"€": "EUR", "$": "USD", "£": "GBP", "₨": "PKR", "Rs": "PKR", "₹": "INR"}


def convert(amount: float | None, from_currency: str | None = "EUR", to_currency: str | None = "EUR") -> float | None:
    amt = _finite_float(amount)
    if amt is None:
        return None
    f = (from_currency or "EUR").upper()
    t = (to_currency or "EUR").upper()
    if f == t:
        return round(amt, 2)
    rf = EUR_RATES.get(f)
    rt = EUR_RATES.get(t)
    if not rf or not rt:
        return None
    return round(amt * rf / rt, 2)


# --------------------------------------------------------------------------- dates
def parse_iso_date(text: str | None):
    """Best-effort ISO date parse from strings like '2027-01-15' or '15 Jan 2027'."""
    if not text:
        return None
    from datetime import date, datetime

    text = text.strip()
    for fmt in ("%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%b %d, %Y", "%B %d, %Y", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None

# --------------------------------------------------------------------------- field affinity
FIELD_CLUSTERS: list[list[str]] = [
    ["computer science", "informatics", "artificial intelligence", "machine learning",
     "data science", "data analytics", "software engineering", "cybersecurity",
     "information technology", "information systems", "computer engineering",
     "business informatics", "computational linguistics", "game development"],
    ["electrical engineering", "electronics", "mechatronics", "embedded systems",
     "control engineering", "telecommunications", "signal processing"],
    ["mechanical engineering", "aerospace engineering", "automotive engineering",
     "manufacturing engineering", "materials science"],
    ["civil engineering", "structural engineering", "architecture", "urban planning",
     "construction management"],
    ["business administration", "management", "finance", "economics", "accounting",
     "marketing", "international business", "supply chain management", "entrepreneurship"],
    ["mathematics", "applied mathematics", "statistics", "actuarial science", "physics",
     "operation research", "computational science"],
    ["biotechnology", "bioinformatics", "biomedical engineering", "biology", "biochemistry",
     "molecular biology", "public health", "epidemiology", "neuroscience"],
    ["chemistry", "chemical engineering", "pharmaceutical sciences", "materials chemistry"],
    ["renewable energy", "sustainable energy", "energy engineering", "environmental engineering",
     "environmental science", "climate studies"],
    ["psychology", "cognitive science", "education", "sociology", "social work",
     "public policy", "international relations", "political science"],
    ["law", "legal studies", "international law", "human rights"],
    ["medicine", "nursing", "pharmacy", "dentistry", "veterinary science"],
]


def field_affinity(a: str | None, b: str | None) -> float:
    """0..1 affinity between two field names.

    Exact/near match -> 1.0, adjacent fields in the same cluster -> 0.65,
    otherwise falls back to token similarity.
    """
    if not a or not b:
        return 0.0
    sim = text_similarity(a, b)
    if sim >= 0.99:
        return 1.0
    la, lb = a.strip().lower(), b.strip().lower()
    for cluster in FIELD_CLUSTERS:
        def _hit(text: str) -> bool:
            return any(c == text or c in text or text in c for c in cluster)
        if _hit(la) and _hit(lb):
            return max(sim, 0.65)
    return sim

# --------------------------------------------------------------------------- intakes
_INTAKE_GROUPS = {
    "fall": {"fall", "autumn", "winter"},
    "autumn": {"fall", "autumn", "winter"},
    "winter": {"fall", "autumn", "winter"},
    "spring": {"spring", "summer"},
    "summer": {"spring", "summer"},
}


def _intake_parts(text: str) -> tuple[str, str | None]:
    parts = (text or "").strip().lower().split()
    season = parts[0] if parts else ""
    year = next((p for p in parts if p.isdigit() and len(p) == 4), None)
    return season, year


def intake_matches(desired: str | None, available: list[str] | None) -> bool | None:
    """Does any available intake satisfy the desired intake?

    Returns None when the comparison is not possible (no data published).
    """
    if not desired or desired.strip().lower() in ("flexible", "any", ""):
        return None
    if not available:
        return None

    want_season, want_year = _intake_parts(desired)
    group = _INTAKE_GROUPS.get(want_season, {want_season})

    for option in available:
        opt_season, opt_year = _intake_parts(option)
        season_ok = opt_season in group
        year_ok = (want_year is None) or (opt_year == want_year)
        if season_ok and year_ok:
            return True
    return False