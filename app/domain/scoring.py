"""Transparent recommendation scoring & ranking.

Weights (initial design weights — tune with real outcome data, they are not
validated admission predictors):

    academic compatibility      30%
    budget compatibility        25%
    country / programme fit     20%
    scholarship compatibility   15%
    language compatibility      10%

Hard rule: mandatory eligibility is evaluated FIRST. A program the student
clearly cannot enter is never promoted by country or scholarship scores — it is
classified `excluded` and ranked last (and hidden unless requested).
"""
from __future__ import annotations

from typing import Any

from app.domain.normalize import convert, field_affinity, intake_matches, text_similarity, to_gpa4

WEIGHTS = {
    "academic": 0.30,
    "budget": 0.25,
    "preference": 0.20,
    "scholarship": 0.15,
    "language": 0.10,
}

#: Indicative annual living costs (EUR) — clearly labelled as estimates in the UI.
LIVING_COST_EUR = {
    "Germany": 12000, "Italy": 9000, "Poland": 7000, "Hungary": 7000, "Czechia": 8000,
    "Netherlands": 13000, "Sweden": 12000, "Finland": 11000, "Norway": 15000, "Denmark": 14000,
    "Austria": 12000, "Belgium": 12000, "Spain": 10000, "Portugal": 9000, "France": 12000,
    "Ireland": 14000, "Switzerland": 20000, "United Kingdom": 16000, "United States": 20000,
    "Canada": 15000, "Australia": 18000, "Türkiye": 7000, "Turkey": 7000, "UAE": 14000,
    "China": 8000, "Japan": 11000, "South Korea": 11000, "Malaysia": 7000, "Saudi Arabia": 10000,
}
DEFAULT_LIVING_EUR = 11000


def estimate_annual_cost(program: dict[str, Any], to_currency: str = "EUR") -> dict[str, Any]:
    """Tuition (international) + indicative living cost, converted to `to_currency`."""
    country = (program.get("country") or "").strip()
    living_eur = LIVING_COST_EUR.get(country, DEFAULT_LIVING_EUR)
    tuition = program.get("annual_tuition")
    tuition_cur = program.get("currency") or "EUR"
    tuition_eur = convert(tuition, tuition_cur, "EUR") if tuition is not None else None

    total_eur = None
    if tuition_eur is not None:
        total_eur = tuition_eur + living_eur

    return {
        "tuition": convert(tuition, tuition_cur, to_currency) if tuition is not None else None,
        "tuition_known": tuition is not None,
        "tuition_currency": to_currency,
        "living_estimate": round(convert(living_eur, "EUR", to_currency), 2),
        "total_estimate": round(convert(total_eur, "EUR", to_currency), 2) if total_eur else None,
        "living_is_estimate": True,
        "living_basis": f"Indicative average for {country or 'this country'} (EUR {living_eur:,}/yr)",
    }


def _academic_component(student: dict, program: dict, elig: dict) -> tuple[float, str]:
    """0..1 — how comfortably the student clears academic requirements."""
    if elig["eligibility"] == "not_eligible":
        return 0.0, "Mandatory academic requirement not met"

    margin_points: list[float] = []
    notes: list[str] = []

    req_cgpa = None
    for c in elig["checks"]:
        if c["kind"] == "min_cgpa" and c["required"]:
            if c["status"] == "pass":
                # margin relative to a full point on the 4.0 scale
                student_gpa4 = to_gpa4(student.get("cgpa"), student.get("cgpa_scale") or 4.0) or 0
                # reconstruct required value from text "3.0 / 4.0"
                rv = (c.get("required_value") or "").split("/")[0].strip()
                try:
                    req_cgpa = float(rv)
                except ValueError:
                    req_cgpa = None
                if req_cgpa:
                    req_gpa4 = to_gpa4(req_cgpa, 4.0) or req_cgpa
                    margin = (student_gpa4 - req_gpa4) / 0.75   # 0.75 GPA points -> full credit
                    margin_points.append(max(0.25, min(1.0, margin)))
                    notes.append(f"{student_gpa4} vs required {req_gpa4} on a 4.0 scale")
            elif c["status"] == "unknown":
                margin_points.append(0.5)
    base = sum(margin_points) / len(margin_points) if margin_points else 0.6
    if elig["eligibility"] == "potentially_eligible":
        base = min(base, 0.6)
    return round(base, 3), ("; ".join(notes) if notes else "Based on published academic requirements")


def _budget_component(student: dict, prefs: dict, program: dict) -> tuple[float, str]:
    budget = prefs.get("tuition_budget_annual")
    cur = prefs.get("currency") or "EUR"
    tuition = program.get("annual_tuition")
    if budget is None:
        return 0.7, "No tuition budget set — affordability not assessed"
    if tuition is None:
        return 0.6, "Tuition fee not published — affordability uncertain"

    tuition_in_cur = convert(tuition, program.get("currency") or "EUR", cur)
    if tuition_in_cur is None:
        return 0.6, "Could not convert tuition currency"

    ratio = tuition_in_cur / budget if budget > 0 else float("inf")
    if ratio <= 1.0:
        pts = 1.0 - min(0.25, ratio * 0.25) * 0.0  # within budget: full credit
        pts = 1.0 if ratio <= 0.85 else 0.9
        note = f"Tuition {cur} {tuition_in_cur:,.0f} is within your {cur} {budget:,.0f} budget"
    elif ratio <= 1.25:
        pts = 0.55
        note = (f"Tuition {cur} {tuition_in_cur:,.0f} is ~{(ratio - 1) * 100:.0f}% above your "
                f"{cur} {budget:,.0f} budget — feasible only with funding")
    elif ratio <= 1.6:
        pts = 0.25
        note = (f"Tuition {cur} {tuition_in_cur:,.0f} is well above your {cur} {budget:,.0f} budget")
    else:
        pts = 0.0
        note = (f"Tuition {cur} {tuition_in_cur:,.0f} far exceeds your {cur} {budget:,.0f} budget")
    return round(pts, 3), note


def _preference_component(prefs: dict, program: dict, intent: dict) -> tuple[float, str]:
    points: list[float] = []
    notes: list[str] = []

    countries = [c.lower() for c in (intent.get("countries") or prefs.get("preferred_countries") or [])]
    program_country = (program.get("country") or "").lower()
    if countries:
        if program_country in countries:
            points.append(1.0)
            notes.append(f"{program.get('country')} is one of your preferred countries")
        else:
            points.append(0.15)
            notes.append(f"{program.get('country')} is outside your preferred countries")

    desired_field = intent.get("field") or prefs.get("desired_field")
    if desired_field:
        sim = max(field_affinity(desired_field, program.get("field")),
                  text_similarity(desired_field, program.get("name")))
        points.append(min(1.0, sim * 1.15))
        if sim >= 0.6:
            notes.append(f"Programme field matches “{desired_field}”")
        else:
            notes.append(f"Field partially matches “{desired_field}”")

    desired_degree = intent.get("degree") or prefs.get("desired_degree")
    if desired_degree and program.get("degree_level"):
        ok = desired_degree.lower()[:4] in (program.get("degree_level") or "").lower()
        points.append(1.0 if ok else 0.2)
        if ok:
            notes.append(f"{program.get('degree_level')} level as requested")

    intake = intent.get("intake") or prefs.get("preferred_intake")
    intakes = program.get("intakes") or []
    matched = intake_matches(intake, intakes)
    if matched is not None:
        points.append(1.0 if matched else 0.35)
        notes.append(f"{intake} intake available" if matched
                     else f"{intake} intake not listed — available: {', '.join(intakes)}")

    if not points:
        return 0.7, "No country/field preferences set"
    return round(sum(points) / len(points), 3), "; ".join(notes)


def _scholarship_component(prefs: dict, program: dict, elig_sc: list[dict]) -> tuple[float, str]:
    matches = elig_sc or []
    tier = (prefs.get("scholarship_preference") or "Any available funding").lower()
    costs = prefs.get("tuition_budget_annual")
    tuition = program.get("annual_tuition")
    needs = bool(prefs.get("needs_funding")) or "fully" in tier

    if matches:
        best = max(matches, key=lambda m: m.get("fit_score", 0))
        pts = 0.75 + 0.25 * min(1.0, best.get("fit_score", 0))
        names = ", ".join(m["name"] for m in matches[:2])
        note = f"{len(matches)} scholarship option(s) match: {names}"
        return round(min(1.0, pts), 3), note

    if needs:
        return 0.15, "You need funding but no matching scholarship was found"
    if tuition is not None and costs is not None and convert(tuition, program.get("currency") or "EUR",
                                                             prefs.get("currency") or "EUR") <= costs:
        return 0.55, "No scholarship listed, but tuition already fits your budget"
    return 0.35, "No scholarship information found for this programme"


def _language_component(student: dict, elig: dict) -> tuple[float, str]:
    lang_checks = [c for c in elig["checks"] if c["kind"] in ("ielts", "toefl") and c["required"]]
    if not lang_checks:
        return 0.8, "No English requirement published for this programme"
    c = lang_checks[0]
    if c["status"] == "pass":
        try:
            student_score = float(c["student_value"])
            req_score = float(c["required_value"])
            margin = (student_score - req_score) / 1.0
            return round(min(1.0, 0.72 + 0.28 * max(0.0, margin)), 3), (
                f"{c['kind'].upper()} {student_score} meets the {req_score} requirement")
        except (TypeError, ValueError):
            return 0.85, "English requirement met"
    if c["status"] == "fail":
        return 0.0, f"{c['kind'].upper()} score below the published requirement"
    return 0.45, "English requirement still needs confirmation"


def classify_bucket(eligibility: str, academic_pts: float, score: float) -> str:
    """ambitious (reach) / target (match) / safer (likely) / excluded."""
    if eligibility == "not_eligible":
        return "excluded"
    if eligibility == "potentially_eligible":
        return "ambitious"
    if academic_pts >= 0.8 and score >= 70:
        return "safer"
    if academic_pts >= 0.45 and score >= 50:
        return "target"
    return "ambitious"


def score_program(student: dict, prefs: dict, program: dict, elig: dict,
                  intent: dict, scholarship_matches: list[dict] | None = None) -> dict[str, Any]:
    """Compute the 0-100 ranking score with an explicit, inspectable breakdown."""
    scholarship_matches = scholarship_matches or []
    academic_pts, academic_note = _academic_component(student, program, elig)
    budget_pts, budget_note = _budget_component(student, prefs, program)
    pref_pts, pref_note = _preference_component(prefs, program, intent)
    schol_pts, schol_note = _scholarship_component(prefs, program, scholarship_matches)
    lang_pts, lang_note = _language_component(student, elig)

    components = {
        "academic": (academic_pts, academic_note),
        "budget": (budget_pts, budget_note),
        "preference": (pref_pts, pref_note),
        "scholarship": (schol_pts, schol_note),
        "language": (lang_pts, lang_note),
    }

    breakdown: dict[str, Any] = {}
    total = 0.0
    for key, (pts, note) in components.items():
        weight = WEIGHTS[key]
        points = round(pts * weight * 100, 2)
        total += points
        breakdown[key] = {
            "weight": weight,
            "raw": pts,
            "points": points,
            "max_points": round(weight * 100, 2),
            "note": note,
        }

    bucket = classify_bucket(elig["eligibility"], academic_pts, total)
    cost = estimate_annual_cost(program, prefs.get("currency") or "EUR")

    return {
        "score": round(total, 1),
        "score_breakdown": breakdown,
        "bucket": bucket,
        "estimated_annual_cost": cost["total_estimate"],
        "cost_currency": cost["tuition_currency"],
        "cost_detail": cost,
    }


def build_reasons(program: dict, elig: dict, scoring: dict, prefs: dict,
                  scholarship_matches: list[dict]) -> list[str]:
    """Human-readable 'why recommended' — ordered by impact, deterministic."""
    reasons: list[str] = []

    # 1. eligibility verdict first — it is the gate
    if elig["eligibility"] == "eligible":
        reasons.append(f"Eligible: all {elig['mandatory_count']} published mandatory requirements are met.")
    elif elig["eligibility"] == "potentially_eligible":
        reasons.append("Potentially eligible — confirmation needed on: " + "; ".join(elig["missing_info"]) + ".")
    else:
        reasons.append("Not eligible: " + "; ".join(elig["failed"]) + ".")

    # 2. strongest score components
    breakdown = scoring["score_breakdown"]
    ordered = sorted(breakdown.items(), key=lambda kv: kv[1]["raw"], reverse=True)
    for key, data in ordered[:3]:
        if data["raw"] >= 0.5:
            reasons.append(f"{key.capitalize()}: {data['note']}.")

    # 3. funding
    if scholarship_matches:
        top = max(scholarship_matches, key=lambda m: m.get("fit_score", 0))
        cov = top.get("coverage", "partial").replace("_", " ")
        reasons.append(f"Funding: {top['name']} ({cov}) is a potential match.")
    elif (prefs.get("scholarship_preference") or "").lower().startswith("fully"):
        reasons.append("Funding: you asked for fully funded options, but none was found for this programme.")

    # 4. warnings
    for key, data in ordered:
        if data["raw"] <= 0.25:
            reasons.append(f"Caution — {data['note']}.")

    deadline = program.get("application_deadline")
    if deadline:
        reasons.append(f"Deadline: {deadline}")
    if program.get("data_quality") != "verified":
        reasons.append("Data quality: some fields need manual verification on the official page.")

    return reasons


def match_scholarships(student: dict, prefs: dict, scholarships: list[dict]) -> list[dict]:
    """Score scholarships against profile/budget. Deterministic, no invention."""
    out: list[dict] = []
    student_gpa4 = to_gpa4(student.get("cgpa"), student.get("cgpa_scale") or 4.0)
    tier = (prefs.get("scholarship_preference") or "Any available funding").lower()

    for s in scholarships:
        min_cgpa = s.get("min_cgpa")
        eligible = True
        notes: list[str] = []

        if min_cgpa is not None and student_gpa4 is not None:
            if student_gpa4 < to_gpa4(min_cgpa, 4.0):
                eligible = False
                notes.append(f"Requires CGPA {min_cgpa} — you have ≈{student_gpa4} (4.0 scale)")
        elif min_cgpa is not None:
            notes.append("Add your CGPA to check this scholarship's threshold")

        coverage = (s.get("coverage") or "partial").lower()
        fit = 0.5
        if coverage == "full":
            fit += 0.35
        elif coverage in ("tuition_waiver", "partial"):
            fit += 0.2
        if "fully" in tier and coverage == "full":
            fit += 0.15
        if "partial" in tier and coverage in ("partial", "tuition_waiver"):
            fit += 0.1
        if not eligible:
            fit *= 0.25

        out.append({
            "id": s.get("id"),
            "name": s.get("name"),
            "coverage": coverage,
            "amount_per_year": s.get("amount_per_year"),
            "currency": s.get("currency"),
            "deadline": s.get("deadline"),
            "url": s.get("url"),
            "min_cgpa": min_cgpa,
            "eligible_by_profile": eligible,
            "fit_score": round(min(1.0, fit), 3),
            "notes": notes,
        })

    out.sort(key=lambda x: (not x["eligible_by_profile"], -x["fit_score"]))
    return out
