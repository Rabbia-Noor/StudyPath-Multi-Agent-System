"""Rule-based eligibility engine (deterministic, unit-tested).

Input:  a normalised *profile dict* and a *program dict* (with requirements).
Output: eligibility verdict + per-requirement check rows + missing info list.

Verdict semantics
-----------------
eligible              every known MANDATORY requirement is met
potentially_eligible  some mandatory requirements pass, at least one is unknown/unverifiable
not_eligible          at least one mandatory requirement is confirmed unmet
unknown               nothing could be confirmed (no published requirements, or all unknown)

Meeting minimum requirements is NOT a prediction of admission.
"""
from __future__ import annotations

from typing import Any

from app.domain.normalize import (
    degree_level,
    field_match,
    parse_scale,
    to_gpa4,
)

PASS, FAIL, UNKNOWN, NOT_REQUIRED = "pass", "fail", "unknown", "not_required"


def _check(kind: str, label: str, required: bool, status: str,
           student_value: str | None = None, required_value: str | None = None,
           detail: str | None = None) -> dict[str, Any]:
    out = {
        "kind": kind, "label": label, "required": required, "status": status,
        "student_value": student_value, "required_value": required_value,
    }
    if detail:
        out["detail"] = detail
    return out


# --------------------------------------------------------------------------- individual checks
def _check_cgpa(student: dict, req: dict, required: bool) -> dict[str, Any]:
    min_val = req.get("numeric_value")
    label = req.get("label") or "Minimum CGPA"
    if min_val is None:
        return _check("min_cgpa", label, required, UNKNOWN, detail="Published CGPA threshold not extracted")
    req_scale = parse_scale(req.get("value"), default=4.0)
    req_gpa4 = to_gpa4(min_val, req_scale) or min_val

    student_gpa4 = to_gpa4(student.get("cgpa"), student.get("cgpa_scale") or 4.0)
    if student_gpa4 is None:
        return _check("min_cgpa", label, required, UNKNOWN,
                      required_value=f"{min_val} / {req_scale}",
                      detail="Your CGPA is not in your profile yet")

    ok = student_gpa4 >= req_gpa4 - 1e-9
    detail = None
    if (student.get("cgpa_scale") or 4.0) != req_scale:
        detail = (f"Compared after converting your CGPA ({student.get('cgpa')}/{student.get('cgpa_scale')}) "
                  f"to an approximate 4.0 scale ({student_gpa4}).")
    return _check(
        "min_cgpa", label, required, PASS if ok else FAIL,
        student_value=f"{student.get('cgpa')}/{student.get('cgpa_scale')} (≈{student_gpa4} on 4.0 scale)",
        required_value=f"{min_val} / {req_scale}",
        detail=detail,
    )


def _check_degree(student: dict, req: dict, required: bool) -> dict[str, Any]:
    accepted = req.get("value") or ""
    label = req.get("label") or "Previous degree"
    accepted_list = [p.strip() for p in accepted.replace(" or ", ",").split(",") if p.strip()]
    student_level = degree_level(student.get("degree"))
    if not student_level:
        return _check("required_degree", label, required, UNKNOWN,
                      required_value=accepted, detail="Degree not in your profile yet")

    accepted_levels = {degree_level(a) for a in accepted_list} - {None}
    if not accepted_levels:
        # not degree-level words, treat as field names
        ok, conf = field_match(student.get("major"), accepted_list)
        status = PASS if ok else (UNKNOWN if ok is None else FAIL)
        return _check("required_degree", label, required, status,
                      student_value=student.get("degree"), required_value=accepted)

    ok = student_level in accepted_levels
    return _check("required_degree", label, required, PASS if ok else FAIL,
                  student_value=f"{student.get('degree')} ({student_level})",
                  required_value=accepted)


def _check_field(student: dict, req: dict, required: bool) -> dict[str, Any]:
    accepted = req.get("value")
    label = req.get("label") or "Relevant field of study"
    ok, conf = field_match(student.get("major"), accepted)
    if ok is None:
        detail = ("Your major is related but not an exact match — the university decides equivalence."
                  if conf > 0 else "Your major is not in your profile yet")
        return _check("required_field", label, required, UNKNOWN,
                      student_value=student.get("major"), required_value=accepted, detail=detail)
    return _check("required_field", label, required, PASS if ok else FAIL,
                  student_value=student.get("major"), required_value=accepted)


def _check_language(student: dict, req: dict, required: bool, kind: str) -> dict[str, Any]:
    """Single-test check. Used for display and inside the English group."""
    min_val = req.get("numeric_value")
    label = req.get("label") or ("IELTS" if kind == "ielts" else "TOEFL")
    if min_val is None:
        return _check(kind, label, required, UNKNOWN, detail="Published threshold not extracted")

    score = student.get(kind)
    if score is not None:
        ok = float(score) >= float(min_val)
        return _check(kind, label, required, PASS if ok else FAIL,
                      student_value=f"{score}", required_value=f"{min_val}")
    return _check(kind, label, required, UNKNOWN, required_value=f"{min_val}",
                  detail=f"No {kind.upper()} score in your profile yet")


def _english_group_checks(student: dict, rows: list[dict]) -> list[dict[str, Any]]:
    """Universities usually accept IELTS *or* TOEFL — they are alternatives, not
    two separate obligations. Evaluate the group as a logical OR so a student with
    IELTS 6.5 is not marked 'pending' merely because they have no TOEFL score."""
    per_test = [_check_language(student, r, True, (r.get("kind") or "").lower()) for r in rows]
    if not per_test:
        return []

    below = [c for c in per_test if c["status"] == FAIL]
    absent = [c for c in per_test if c["status"] == UNKNOWN]

    if any(c["status"] == PASS for c in per_test):
        status, detail = PASS, "At least one accepted English test is satisfied"
    elif below and absent:
        # a score is recorded but too low, and an alternative test has not been taken yet —
        # the requirement can still be satisfied, so this is NOT a hard failure.
        status = UNKNOWN
        got = ", ".join(f"{c['kind'].upper()} {c['student_value']} (needs {c['required_value']})"
                        for c in below)
        todo = ", ".join(c["kind"].upper() for c in absent)
        detail = (f"{got} — below the requirement. You could instead satisfy this with "
                  f"{todo}.")
    elif below:
        status = FAIL
        got = ", ".join(f"{c['kind'].upper()} {c['student_value']} (needs {c['required_value']})"
                        for c in below)
        detail = f"All reported scores are below the published thresholds: {got}."
    else:
        status = UNKNOWN
        detail = "No accepted English score recorded yet"

    options = ", ".join(
        f"{c['kind'].upper()} {c['required_value']}" for c in per_test if c.get("required_value")
    )
    student_bits = ", ".join(
        f"{c['kind'].upper()} {c['student_value']}" for c in per_test if c.get("student_value")
    )

    group = _check(
        "english", "English language requirement (any accepted test)", True, status,
        student_value=student_bits or None,
        required_value=options or None,
        detail=detail,
    )

    # informational per-test rows (do not count toward the mandatory tally)
    informational = [
        {**c, "required": False, "informational": True, "label": f"{c['kind'].upper()} option"}
        for c in per_test
    ]
    return [group, *informational]


def _check_numeric(student_key: str, student: dict, req: dict, required: bool,
                   kind: str, unit: str = "") -> dict[str, Any]:
    min_val = req.get("numeric_value")
    label = req.get("label") or kind.replace("_", " ").title()
    student_val = student.get(student_key)
    if min_val is None:
        return _check(kind, label, required, UNKNOWN, detail="Published threshold not extracted")
    if student_val is None:
        return _check(kind, label, required, UNKNOWN, required_value=f"{min_val}{unit}",
                      detail="Not in your profile yet")
    ok = float(student_val) >= float(min_val)
    return _check(kind, label, required, PASS if ok else FAIL,
                  student_value=f"{student_val}{unit}", required_value=f"{min_val}{unit}")


# --------------------------------------------------------------------------- engine
_PROCESS_KEYWORDS = (
    "pre-check", "precheck", "uni-assist", "uniassist", "assessment", "aptitude", "interview",
    "verification", "document check", "curriculum analysis", "eignungs", "application fee",
    "registration", "enrolment", "enrollment", "visa",
)


def _is_process_requirement(label: str) -> bool:
    """True when a requirement is an application-process step rather than an
    eligibility criterion that can be checked against a student profile."""
    low = (label or "").lower()
    return any(k in low for k in _PROCESS_KEYWORDS)


def evaluate(student: dict[str, Any], program: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a profile against a program's requirement set.

    `student`  : dict with keys degree, major, cgpa, cgpa_scale, ielts, toefl, gre,
                 gmat, work_experience_years, research_experience
    `program`  : dict with key `requirements` = list of requirement dicts
                 {kind, label, value, numeric_value, priority}
    """
    requirements = program.get("requirements") or []
    checks: list[dict[str, Any]] = []

    english_rows: list[dict] = []
    for req in requirements:
        kind = (req.get("kind") or "other").lower()
        if kind in ("ielts", "toefl"):
            english_rows.append(req)          # evaluated together as one OR-group
            continue

        required = (req.get("priority") or "mandatory").lower() == "mandatory"
        if kind == "min_cgpa":
            checks.append(_check_cgpa(student, req, required))
        elif kind == "required_degree":
            checks.append(_check_degree(student, req, required))
        elif kind == "required_field":
            checks.append(_check_field(student, req, required))
        elif kind == "gre":
            checks.append(_check_numeric("gre", student, req, required, "gre", ""))
        elif kind == "gmat":
            checks.append(_check_numeric("gmat", student, req, required, "gmat", ""))
        elif kind == "work_experience":
            checks.append(_check_numeric("work_experience_years", student, req, required,
                                         "work_experience", " yrs"))
        elif kind == "research_experience":
            has = bool((student.get("research_experience") or "").strip())
            checks.append(_check("research_experience", req.get("label") or "Research experience",
                                 required, PASS if has else (FAIL if required else UNKNOWN),
                                 student_value="Provided" if has else "Not provided"))
        else:
            label = req.get("label") or kind
            if _is_process_requirement(label):
                # Administrative/application-process step (Uni-Assist pre-check, aptitude
                # assessment, interview, document verification...). It cannot be evaluated
                # from a profile and it is not an eligibility criterion — Agent 2 turns it
                # into a checklist item / task instead of blocking the match here.
                row = _check(kind, label, False, UNKNOWN, required_value=req.get("value"),
                             detail="Application-process step — handled in your application plan, "
                                    "does not affect eligibility")
                row["process"] = True
                checks.append(row)
            else:
                checks.append(_check(kind, label, required, UNKNOWN,
                                     required_value=req.get("value"),
                                     detail="Cannot be verified from your profile — check the official page"))

    # IELTS and TOEFL are alternative routes to the same requirement.
    if english_rows:
        group_required = any((r.get("priority") or "mandatory").lower() == "mandatory"
                             for r in english_rows)
        group_checks = _english_group_checks(student, english_rows)
        if not group_required:
            group_checks[0]["required"] = False
        checks.extend(group_checks)

    mandatory = [c for c in checks if c["required"]]
    fails = [c for c in mandatory if c["status"] == FAIL]
    unknowns = [c for c in mandatory if c["status"] == UNKNOWN]

    if fails:
        eligibility = "not_eligible"
    elif not mandatory or not any(
        c["status"] == PASS or (c["status"] == UNKNOWN and c.get("student_value"))
        for c in mandatory
    ):
        eligibility = "unknown"
    elif unknowns:
        eligibility = "potentially_eligible"
    else:
        eligibility = "eligible"

    missing_info = [c["label"] for c in mandatory if c["status"] == UNKNOWN]
    failed = [c["label"] for c in mandatory if c["status"] == FAIL]
    preferred_gaps = [c["label"] for c in checks
                      if not c["required"] and not c.get("process") and c["status"] in (FAIL, UNKNOWN)]
    process_steps = [c["label"] for c in checks if c.get("process")]

    return {
        "eligibility": eligibility,
        "checks": checks,
        "missing_info": missing_info,
        "failed": failed,
        "preferred_gaps": preferred_gaps,
        "process_steps": process_steps,
        "mandatory_count": len(mandatory),
        "passed_count": len([c for c in mandatory if c["status"] == PASS]),
        "summary": _summary(eligibility, failed, missing_info),
    }


def _summary(eligibility: str, failed: list[str], unknown: list[str]) -> str:
    if eligibility == "eligible":
        return "All known mandatory requirements are met."
    if eligibility == "not_eligible":
        return "Not eligible: " + "; ".join(failed) + "."
    if eligibility == "unknown":
        return "Unknown — not enough published or profile information to decide."
    if unknown:
        return "Potentially eligible — needs confirmation: " + "; ".join(unknown) + "."
    return "Potentially eligible — requirements could not be fully verified."