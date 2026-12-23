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

import math
from typing import Any

from app.domain.normalize import (
    convert,
    field_affinity,
    intake_matches,
    parse_scale,
    text_similarity,
    to_gpa4,
)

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


def _to_finite_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _safe_convert(amount: float | int | None, from_cur: str, to_cur: str) -> float | None:
    amt = _to_finite_float(amount)
    if amt is None:
        return None
    val = convert(amt, from_cur, to_cur)
    if val is not None:
        out = _to_finite_float(val)
        if out is not None:
            return out
    if (from_cur or "").upper() == (to_cur or "").upper():
        return amt
    return None


def estimate_annual_cost(program: dict[str, Any], to_currency: str = "EUR") -> dict[str, Any]:
    target_cur = (to_currency or program.get("currency") or "EUR").upper()
    country = (program.get("country") or "").strip()
    living_eur = LIVING_COST_EUR.get(country, DEFAULT_LIVING_EUR)

    tuition = _to_finite_float(program.get("annual_tuition"))
    tuition_cur = (program.get("currency") or "EUR").upper()
    tuition_eur = _safe_convert(tuition, tuition_cur, "EUR") if tuition is not None else None
    tuition_conv = _safe_convert(tuition, tuition_cur, target_cur) if tuition is not None else None

    semester_fee = _to_finite_float(program.get("semester_contribution_annual"))
    semester_cur = (program.get("semester_contribution_currency") or tuition_cur).upper()
    semester_eur = (
        _safe_convert(semester_fee, semester_cur, "EUR")
        if semester_fee is not None else None
    )
    semester_conv = (
        _safe_convert(semester_fee, semester_cur, target_cur)
        if semester_fee is not None else None
    )

    living_conv = _safe_convert(living_eur, "EUR", target_cur)

    total_eur = None
    if tuition_eur is not None:
        total_eur = tuition_eur + living_eur + (semester_eur or 0.0)

    total_conv = _safe_convert(total_eur, "EUR", target_cur) if total_eur is not None else None
    if total_conv is None and tuition_conv is not None and living_conv is not None:
        total_conv = tuition_conv + living_conv + (semester_conv or 0.0)

    effective_cur = target_cur if total_conv is not None else tuition_cur

    return {
        "tuition": round(tuition_conv, 2) if tuition_conv is not None else None,
        "tuition_currency": target_cur if tuition_conv is not None else tuition_cur,
        "cost_currency": effective_cur,
        "living_estimate": round(living_conv, 2) if living_conv is not None else None,
        "semester_contribution": (
            round(semester_conv, 2) if semester_conv is not None else None
        ),
        "total_estimate": round(total_conv, 2) if total_conv is not None else None,
        "tuition_known": tuition is not None,
        "semester_fee_known": semester_eur is not None,
        "living_is_estimate": True,
        "living_basis": f"Indicative living cost: EUR {living_eur:,}/year",
    }


def _academic_component(student: dict, program: dict, elig: dict) -> tuple[float, str]:
    """0..1 — how comfortably the student clears academic requirements."""
    if elig["eligibility"] == "not_eligible":
        return 0.0, "Mandatory academic requirement not met"

    margin_points: list[float] = []
    notes: list[str] = []

    student_cgpa = _to_finite_float(student.get("cgpa"))
    student_scale = _to_finite_float(student.get("cgpa_scale")) or 4.0
    student_gpa4 = to_gpa4(student_cgpa, student_scale) if student_cgpa is not None else None

    for c in elig["checks"]:
        if c["kind"] == "min_cgpa" and c["required"]:
            if c["status"] == "pass" and student_gpa4 is not None:
                rv = c.get("required_value") or ""
                req_scale = parse_scale(rv, default=4.0)
                num_part = rv.split("/")[0].strip()
                req_cgpa = _to_finite_float(num_part)
                if req_cgpa is not None:
                    req_gpa4 = to_gpa4(req_cgpa, req_scale)
                    if req_gpa4 is None:
                        req_gpa4 = req_cgpa
                    margin = (student_gpa4 - req_gpa4) / 0.75
                    margin_points.append(max(0.25, min(1.0, margin)))
                    notes.append(f"{student_gpa4} vs required {req_gpa4} on a 4.0 scale")
            elif c["status"] == "unknown":
                margin_points.append(0.5)
    base = sum(margin_points) / len(margin_points) if margin_points else 0.6
    if elig["eligibility"] == "potentially_eligible":
        base = min(base, 0.6)
    return round(base, 3), ("; ".join(notes) if notes else "Based on published academic requirements")


def _budget_component(student: dict, prefs: dict, program: dict) -> tuple[float, str]:
    cur = (prefs.get("currency") or program.get("currency") or "EUR").upper()
    tuition_budget = _to_finite_float(prefs.get("tuition_budget_annual"))
    living_budget = _to_finite_float(prefs.get("living_budget_annual"))

    cost = estimate_annual_cost(program, cur)

    tuition = cost["tuition"]
    total = cost["total_estimate"]

    if tuition_budget is None:
        return 0.5, "No tuition budget set; affordability not assessed"

    if tuition is None:
        return 0.4, "Tuition unknown; total affordability cannot be assessed"

    if living_budget is None:
        if tuition <= tuition_budget:
            return 0.7, (
                f"Tuition fits your {cur} {tuition_budget:,.0f} tuition budget, "
                "but total affordability is unconfirmed because living budget is missing"
            )
        return 0.0, "Tuition exceeds your tuition budget"

    total_budget = tuition_budget + living_budget

    if total is None:
        return 0.4, "Total annual cost unavailable"

    if total <= total_budget:
        return 1.0, f"Estimated total cost {cur} {total:,.0f} fits combined budget {cur} {total_budget:,.0f}"

    if total <= total_budget * 1.25:
        return 0.4, f"Estimated total cost {cur} {total:,.0f} exceeds combined budget {cur} {total_budget:,.0f}"

    return 0.0, f"Estimated total cost {cur} {total:,.0f} exceeds combined budget {cur} {total_budget:,.0f}"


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
    costs = _to_finite_float(prefs.get("tuition_budget_annual"))
    tuition = _to_finite_float(program.get("annual_tuition"))
    target_cur = (prefs.get("currency") or program.get("currency") or "EUR").upper()
    needs = bool(prefs.get("needs_funding")) or "fully" in tier

    if matches:
        best = max(matches, key=lambda m: _to_finite_float(m.get("fit_score")) or 0.0)
        best_fit = _to_finite_float(best.get("fit_score")) or 0.0
        pts = 0.75 + 0.25 * min(1.0, best_fit)
        names = ", ".join(m["name"] for m in matches[:2])
        note = f"{len(matches)} scholarship option(s) match: {names}"
        return round(min(1.0, pts), 3), note

    if needs:
        return 0.15, "You need funding but no matching scholarship was found"
    tuition_conv = _safe_convert(tuition, program.get("currency") or "EUR", target_cur) if tuition is not None else None
    if tuition_conv is not None and costs is not None and tuition_conv <= costs:
        return 0.55, "No scholarship listed, but tuition already fits your budget"
    return 0.35, "No scholarship information found for this programme"


def _language_component(student: dict, elig: dict) -> tuple[float, str]:
    checks = elig.get("checks") or []
    english_group = next((c for c in checks if c.get("kind") == "english"), None)
    if english_group is not None:
        status = english_group.get("status")
        if status == "pass":
            return 0.9, "English requirement satisfied via an accepted test"
        if status == "fail":
            return 0.0, "English score below the published requirement"
        return 0.45, "English requirement still needs confirmation"

    lang_checks = [c for c in checks if c.get("kind") in ("ielts", "toefl") and c.get("required")]
    other_lang_checks = [
        c for c in checks
        if c.get("kind") not in ("ielts", "toefl", "english")
        and not c.get("informational")
        and any(tok in (c.get("label") or "").lower() for tok in ("language", "cefr", "german", "italian", "french"))
    ]
    if not lang_checks:
        if other_lang_checks:
            labels = ", ".join(c.get("label") or c["kind"] for c in other_lang_checks[:2])
            return 0.55, f"Additional language check pending confirmation ({labels})"
        return 0.8, "No English test score requirement published for this programme"
    c = lang_checks[0]
    if c["status"] == "pass":
        student_score = _to_finite_float(c.get("student_value"))
        req_score = _to_finite_float(c.get("required_value"))
        if student_score is not None and req_score is not None:
            margin = (student_score - req_score) / 1.0
            return round(min(1.0, 0.72 + 0.28 * max(0.0, margin)), 3), (
                f"{c['kind'].upper()} {student_score} meets the {req_score} requirement")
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
    cost = estimate_annual_cost(program, prefs.get("currency") or program.get("currency") or "EUR")

    return {
        "score": round(total, 1),
        "score_breakdown": breakdown,
        "bucket": bucket,
        "estimated_annual_cost": cost["total_estimate"],
        "cost_currency": cost["cost_currency"],
        "cost_detail": cost,
    }


def build_reasons(program: dict, elig: dict, scoring: dict, prefs: dict,
                  scholarship_matches: list[dict]) -> list[str]:
    """Human-readable 'why recommended' — ordered by impact, deterministic."""
    reasons: list[str] = []

    if elig["eligibility"] == "eligible":
        reasons.append(f"Eligible: all {elig['mandatory_count']} published mandatory requirements are met.")
    elif elig["eligibility"] == "potentially_eligible":
        reasons.append("Potentially eligible — confirmation needed on: " + "; ".join(elig["missing_info"]) + ".")
    else:
        reasons.append("Not eligible: " + "; ".join(elig["failed"]) + ".")

    breakdown = scoring["score_breakdown"]
    ordered = sorted(breakdown.items(), key=lambda kv: kv[1]["raw"], reverse=True)
    for key, data in ordered[:3]:
        if data["raw"] >= 0.5:
            if key == "language" and "No English test score requirement" in data["note"]:
                has_other_lang = any(
                    any(tok in (c.get("label") or "").lower() for tok in ("language", "cefr", "german", "italian", "french"))
                    for c in (elig.get("checks") or [])
                )
                if has_other_lang:
                    continue
            reasons.append(f"{key.capitalize()}: {data['note']}.")

    if scholarship_matches:
        top = max(scholarship_matches, key=lambda m: _to_finite_float(m.get("fit_score")) or 0.0)
        cov = top.get("coverage", "partial").replace("_", " ")
        reasons.append(f"Funding: {top['name']} ({cov}) is a potential match.")
    elif (prefs.get("scholarship_preference") or "").lower().startswith("fully"):
        reasons.append("Funding: you asked for fully funded options, but none was found for this programme.")

    for key, data in ordered:
        if data["raw"] <= 0.25:
            reasons.append(f"Caution — {data['note']}.")

    deadline = program.get("application_deadline")
    if deadline:
        reasons.append(f"Deadline: {deadline}")
    if program.get("data_quality") != "verified" and elig.get("missing_info"):
        reasons.append("Data quality: unverified fields need manual check before applying.")

    return reasons


def match_scholarships(student: dict, prefs: dict, scholarships: list[dict]) -> list[dict]:
    """Score scholarships against profile/budget. Deterministic, no invention."""
    out: list[dict] = []
    student_cgpa = _to_finite_float(student.get("cgpa"))
    student_scale = _to_finite_float(student.get("cgpa_scale")) or 4.0
    student_gpa4 = to_gpa4(student_cgpa, student_scale) if student_cgpa is not None else None
    tier = (prefs.get("scholarship_preference") or "Any available funding").lower()

    for s in scholarships:
        min_cgpa = _to_finite_float(s.get("min_cgpa"))
        eligible = True
        notes: list[str] = []

        if min_cgpa is not None and student_gpa4 is not None:
            req_gpa4 = to_gpa4(min_cgpa, 4.0)
            if req_gpa4 is not None and student_gpa4 < req_gpa4:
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