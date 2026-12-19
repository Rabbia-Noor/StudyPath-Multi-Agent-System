"""Unit tests for the deterministic domain layer (no LLM, no I/O)."""
from __future__ import annotations

import pytest

from app.domain import intent as intent_mod
from app.domain.eligibility import evaluate
from app.domain.normalize import (
    convert,
    degree_level,
    field_affinity,
    intake_matches,
    parse_scale,
    text_similarity,
    to_gpa4,
)
from app.domain.scoring import WEIGHTS, classify_bucket, estimate_annual_cost, match_scholarships, score_program


# --------------------------------------------------------------------------- normalisation
class TestNormalise:
    @pytest.mark.parametrize("value,scale,expected", [
        (3.5, 4.0, 3.5),
        (4.5, 5.0, 3.6),
        (8.0, 10.0, 3.2),
        (85, 100.0, 3.9),
        (70, 100.0, 3.0),
        (None, 4.0, None),
    ])
    def test_gpa_conversion(self, value, scale, expected):
        assert to_gpa4(value, scale) == expected

    @pytest.mark.parametrize("degree,expected", [
        ("BS", "Bachelors"), ("BSc", "Bachelors"), ("B.Tech", "Bachelors"),
        ("MS", "Masters"), ("MSc", "Masters"), ("MBA", "Masters"),
        ("PhD", "Doctoral"), ("M.Phil", None),
    ])
    def test_degree_level(self, degree, expected):
        assert degree_level(degree) == expected

    def test_scale_parsing(self):
        assert parse_scale("3.0 / 4.0") == 4.0
        assert parse_scale("on a 10-point scale") == 10.0
        assert parse_scale("70%") == 100.0
        assert parse_scale(None, default=5.0) == 5.0

    def test_field_affinity_clusters(self):
        assert field_affinity("Computer Science", "Computer Science") == 1.0
        assert field_affinity("Computer Science", "Artificial Intelligence") >= 0.65
        assert field_affinity("Computer Science", "Data Science") >= 0.65
        assert field_affinity("Computer Science", "Mechanical Engineering") < 0.3

    def test_similarity_is_symmetric(self):
        assert text_similarity("Data Science", "data science") == 1.0

    def test_intake_equivalence(self):
        assert intake_matches("Fall 2027", ["Winter 2027"]) is True   # German winter semester
        assert intake_matches("Fall 2027", ["Spring 2027"]) is False
        assert intake_matches("Fall 2027", ["Fall 2026"]) is False
        assert intake_matches("Flexible", ["Fall 2027"]) is None
        assert intake_matches("Fall 2027", []) is None

    def test_currency_conversion(self):
        assert convert(100, "EUR", "EUR") == 100
        assert convert(100, "USD", "EUR") == pytest.approx(92.0)
        assert convert(None, "USD", "EUR") is None
        assert convert(100, "XYZ", "EUR") == 100    # unknown currency: nominal compare


# --------------------------------------------------------------------------- eligibility
def _program(requirements):
    return {"name": "Test MSc", "requirements": requirements}


class TestEligibility:
    def test_all_mandatory_met_is_eligible(self, student_profile):
        program = _program([
            {"kind": "required_degree", "label": "Bachelors", "value": "Bachelors", "priority": "mandatory"},
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.0 / 4.0", "numeric_value": 3.0, "priority": "mandatory"},
            {"kind": "ielts", "label": "IELTS", "numeric_value": 6.5, "priority": "mandatory"},
        ])
        result = evaluate(student_profile, program)
        assert result["eligibility"] == "eligible"
        assert result["failed"] == []
        assert result["missing_info"] == []

    def test_low_cgpa_is_not_eligible(self):
        program = _program([
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.5 / 4.0", "numeric_value": 3.5, "priority": "mandatory"},
        ])
        student = {"degree": "BS", "major": "CS", "cgpa": 2.8, "cgpa_scale": 4.0}
        result = evaluate(student, program)
        assert result["eligibility"] == "not_eligible"
        assert "Min CGPA" in result["failed"]

    def test_no_english_score_is_potentially_eligible(self):
        program = _program([
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.0 / 4.0", "numeric_value": 3.0, "priority": "mandatory"},
            {"kind": "ielts", "label": "IELTS", "numeric_value": 6.5, "priority": "mandatory"},
        ])
        student = {"degree": "BS", "major": "CS", "cgpa": 3.5, "cgpa_scale": 4.0}
        result = evaluate(student, program)
        assert result["eligibility"] == "potentially_eligible"
        assert any("English" in label for label in result["missing_info"])

    def test_ielts_and_toefl_are_alternatives(self, student_profile):
        """IELTS 6.5 must satisfy the requirement even with no TOEFL score."""
        program = _program([
            {"kind": "ielts", "label": "IELTS", "numeric_value": 6.5, "priority": "mandatory"},
            {"kind": "toefl", "label": "TOEFL", "numeric_value": 90, "priority": "mandatory"},
        ])
        result = evaluate(student_profile, program)
        assert result["eligibility"] == "eligible"
        assert result["mandatory_count"] == 1     # the OR-group counts as one requirement

    def test_low_ielts_with_untaken_toefl_stays_open(self):
        """IELTS 6.0 vs a 7.0 requirement, TOEFL not yet taken: the alternative route
        still exists, so this is 'needs confirmation' — not a hard rejection."""
        program = _program([
            {"kind": "ielts", "label": "IELTS", "numeric_value": 7.0, "priority": "mandatory"},
            {"kind": "toefl", "label": "TOEFL", "numeric_value": 100, "priority": "mandatory"},
        ])
        student = {"degree": "BS", "major": "CS", "cgpa": 3.5, "cgpa_scale": 4.0, "ielts": 6.0}
        result = evaluate(student, program)
        assert result["eligibility"] == "potentially_eligible"
        english = next(c for c in result["checks"] if c["kind"] == "english")
        assert "below the requirement" in english["detail"]
        assert "TOEFL" in english["detail"]

    def test_failing_all_reported_language_tests_fails(self):
        """Both tests taken and both below threshold -> genuine failure."""
        program = _program([
            {"kind": "ielts", "label": "IELTS", "numeric_value": 7.0, "priority": "mandatory"},
            {"kind": "toefl", "label": "TOEFL", "numeric_value": 100, "priority": "mandatory"},
        ])
        student = {"degree": "BS", "major": "CS", "cgpa": 3.5, "cgpa_scale": 4.0,
                   "ielts": 6.0, "toefl": 82}
        result = evaluate(student, program)
        assert result["eligibility"] == "not_eligible"

    def test_process_requirement_does_not_block(self, student_profile):
        """Uni-Assist pre-check is an application step, not an eligibility criterion."""
        program = _program([
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.0 / 4.0", "numeric_value": 3.0, "priority": "mandatory"},
            {"kind": "other", "label": "Uni-Assist document pre-check", "value": "Required", "priority": "mandatory"},
        ])
        result = evaluate(student_profile, program)
        assert result["eligibility"] == "eligible"
        assert result["process_steps"] == ["Uni-Assist document pre-check"]

    def test_scale_conversion_is_applied(self):
        """A 5.0-scale CGPA is converted before comparison."""
        program = _program([
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.0 / 4.0", "numeric_value": 3.0, "priority": "mandatory"},
        ])
        student_ok = {"degree": "BS", "major": "CS", "cgpa": 4.0, "cgpa_scale": 5.0}   # -> 3.2
        student_no = {"degree": "BS", "major": "CS", "cgpa": 3.0, "cgpa_scale": 5.0}   # -> 2.4
        assert evaluate(student_ok, program)["eligibility"] == "eligible"
        assert evaluate(student_no, program)["eligibility"] == "not_eligible"

    def test_unknown_requirement_is_reported_not_invented(self, student_profile):
        program = _program([
            {"kind": "min_cgpa", "label": "Min CGPA", "value": "3.0 / 4.0", "numeric_value": 3.0, "priority": "mandatory"},
            {"kind": "portfolio", "label": "Portfolio of projects", "priority": "mandatory"},
        ])
        result = evaluate(student_profile, program)
        assert result["eligibility"] == "potentially_eligible"
        assert any("Portfolio" in label for label in result["missing_info"])


# --------------------------------------------------------------------------- scoring
class TestScoring:
    def test_weights_sum_to_one(self):
        assert sum(WEIGHTS.values()) == pytest.approx(1.0)

    def test_not_eligible_is_always_excluded(self, student_profile):
        program = {"name": "X", "annual_tuition": 0, "currency": "EUR", "country": "Germany",
                   "field": "Computer Science", "degree_level": "Masters", "intakes": ["Fall 2027"]}
        elig = {"eligibility": "not_eligible", "checks": [], "failed": ["Min CGPA"],
                "missing_info": [], "mandatory_count": 1, "passed_count": 0}
        result = score_program(student_profile, {"preferred_countries": ["Germany"]}, program, elig, {})
        assert result["bucket"] == "excluded"
        # even with a perfect country/budget fit, the academic component is zero
        assert result["score_breakdown"]["academic"]["raw"] == 0.0

    def test_budget_within_limit_scores_full(self, student_profile):
        program = {"name": "X", "annual_tuition": 3000, "currency": "EUR", "country": "Germany",
                   "field": "Computer Science", "degree_level": "Masters", "intakes": ["Fall 2027"]}
        elig = {"eligibility": "eligible", "checks": [], "failed": [], "missing_info": [],
                "mandatory_count": 0, "passed_count": 0}
        prefs = {"tuition_budget_annual": 5000, "currency": "EUR", "preferred_countries": ["Germany"]}
        result = score_program(student_profile, prefs, program, elig, {})
        assert result["score_breakdown"]["budget"]["raw"] >= 0.9

    def test_budget_far_over_scores_zero(self, student_profile):
        program = {"name": "X", "annual_tuition": 22000, "currency": "EUR", "country": "Netherlands",
                   "field": "Computer Science", "degree_level": "Masters", "intakes": ["Fall 2027"]}
        elig = {"eligibility": "eligible", "checks": [], "failed": [], "missing_info": [],
                "mandatory_count": 0, "passed_count": 0}
        prefs = {"tuition_budget_annual": 5000, "currency": "EUR", "preferred_countries": ["Netherlands"]}
        result = score_program(student_profile, prefs, program, elig, {})
        assert result["score_breakdown"]["budget"]["raw"] == 0.0

    def test_cost_estimate_marks_living_as_estimate(self):
        cost = estimate_annual_cost({"annual_tuition": 3000, "currency": "EUR", "country": "Germany"})
        assert cost["living_is_estimate"] is True
        assert cost["total_estimate"] == 15000       # 3000 tuition + 12000 Germany living

    def test_bucket_classification(self):
        assert classify_bucket("not_eligible", 1.0, 99) == "excluded"
        assert classify_bucket("potentially_eligible", 0.9, 90) == "ambitious"
        assert classify_bucket("eligible", 0.9, 80) == "safer"
        assert classify_bucket("eligible", 0.5, 60) == "target"

    def test_scholarship_matching_filters_by_cgpa(self):
        scholarships = [
            {"id": "1", "name": "High merit", "coverage": "full", "min_cgpa": 3.9},
            {"id": "2", "name": "Open merit", "coverage": "partial", "min_cgpa": 3.0},
        ]
        student = {"cgpa": 3.5, "cgpa_scale": 4.0}
        matches = match_scholarships(student, {"scholarship_preference": "Partial scholarship acceptable"}, scholarships)
        assert matches[0]["name"] == "Open merit"
        assert matches[0]["eligible_by_profile"] is True
        assert any(m["name"] == "High merit" and not m["eligible_by_profile"] for m in matches)


# --------------------------------------------------------------------------- intent parsing
class TestIntentParsing:
    def test_parses_countries_degree_field_budget(self, sample_prompt):
        result = intent_mod.parse_intent(sample_prompt)
        intent = result["intent"]
        assert set(intent["countries"]) == {"Germany", "Italy"}
        assert intent["degree"] == "Masters"
        assert intent["field"] == "Computer Science"
        assert intent["budget"] == 5000
        assert intent["currency"] == "EUR"

    def test_detects_budget_conflict_with_profile(self, sample_prompt, student_prefs):
        prefs = {**student_prefs, "tuition_budget_annual": 3000}
        result = intent_mod.parse_intent(sample_prompt, {}, prefs)
        conflict_fields = [c["field"] for c in result["conflicts"]]
        assert "tuition_budget_annual" in conflict_fields
        assert any("Budget conflict" in c for c in result["clarifications"])

    def test_detects_country_conflict(self):
        prefs = {"preferred_countries": ["Canada"], "tuition_budget_annual": None}
        result = intent_mod.parse_intent("MS in Computer Science in Germany", {}, prefs)
        assert any(c["field"] == "preferred_countries" for c in result["conflicts"])

    def test_prompt_overrides_profile_in_merge(self, student_prefs):
        prompt = "MS in Computer Science in Italy only, budget €7,000 per year"
        parsed = intent_mod.parse_intent(prompt)
        merged = intent_mod.merge_preferences(student_prefs, parsed["intent"])
        assert merged["preferred_countries"] == ["Italy"]
        assert merged["tuition_budget_annual"] == 7000

    def test_ui_overrides_beat_prompt(self, student_prefs):
        parsed = intent_mod.parse_intent("MS in Computer Science in Italy, budget €7,000")
        merged = intent_mod.merge_preferences(student_prefs, parsed["intent"],
                                              {"override_budget": 2500, "override_countries": ["Poland"]})
        assert merged["tuition_budget_annual"] == 2500
        assert merged["preferred_countries"] == ["Poland"]

    def test_empty_prompt_is_optional(self, student_prefs):
        result = intent_mod.parse_intent("", {}, student_prefs)
        assert result["intent"]["has_custom_instructions"] is False
        merged = intent_mod.merge_preferences(student_prefs, result["intent"])
        assert merged["preferred_countries"] == ["Germany", "Italy"]

    def test_fully_funded_detection(self):
        result = intent_mod.parse_intent("I need a fully funded PhD in Artificial Intelligence")
        assert result["intent"]["scholarship_need"] == "Fully funded preferred"
        assert result["intent"]["degree"] == "Doctoral"
        assert result["intent"]["field"] == "Artificial Intelligence"

    def test_no_ielts_mention_is_noted(self, student_profile):
        result = intent_mod.parse_intent("MS in CS, no IELTS yet", student_profile)
        assert result["intent"]["english_test_pending"] is True
        assert any("IELTS" in c for c in result["clarifications"])

    def test_public_university_preference(self):
        result = intent_mod.parse_intent("MS CS in Germany, prefer public universities with low tuition")
        assert result["intent"]["prefers_public"] is True

    @pytest.mark.parametrize("text,expected", [
        ("budget €5000", 5000), ("budget 5000 EUR", 5000), ("budget $8,000", 8000),
        ("max tuition £9,000", 9000), ("budget PKR 500000", 500000),
    ])
    def test_budget_formats(self, text, expected):
        assert intent_mod.parse_intent(text)["intent"]["budget"] == expected
