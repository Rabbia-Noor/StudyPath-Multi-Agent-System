"""Tests for the live-discovery extractor (offline: no network calls)."""
from __future__ import annotations

from app.services.discovery import discover_program, extract_program_record

SAMPLE_PAGE = """
Master of Science in Computer Science
Technical University of Example

Overview
The MSc Computer Science is a two-year full-time programme taught in English.
Applicants must hold a Bachelor's degree in Computer Science or a related field.

Admission requirements
A minimum CGPA of 3.0 / 4.0 is required.
English proficiency: IELTS 6.5 overall, or TOEFL 90.
GRE is not required.

Tuition fees
Tuition fee for international students is EUR 3,000 per year.

Application
Application deadline: 15 January 2027
Intakes: Winter 2027 and Summer 2027
"""


class TestExtraction:
    def test_extracts_core_fields(self):
        record = extract_program_record(SAMPLE_PAGE, "https://example.edu/msc-cs")

        assert record["degree_level"] == "Masters"
        assert record["annual_tuition"] == 3000
        assert record["currency"] == "EUR"
        assert record["application_deadline"] == "2027-01-15"
        assert record["duration_years"] == 2.0
        assert "Winter 2027" in record["intakes"]

    def test_extracts_requirements_as_unverified(self):
        record = extract_program_record(SAMPLE_PAGE, "https://example.edu/msc-cs")
        kinds = {r["kind"]: r for r in record["requirements"]}

        assert kinds["min_cgpa"]["numeric_value"] == 3.0
        assert kinds["ielts"]["numeric_value"] == 6.5
        assert kinds["toefl"]["numeric_value"] == 90
        assert all(r["verified"] is False for r in record["requirements"])

    def test_no_gre_requirement_is_not_extracted(self):
        record = extract_program_record(SAMPLE_PAGE, "https://example.edu/msc-cs")
        kinds = {r["kind"] for r in record["requirements"]}
        assert "gre" not in kinds

    def test_missing_fields_stay_none_not_invented(self):
        record = extract_program_record("Some page with almost nothing on it.", "https://x.edu/p")
        assert record["annual_tuition"] is None
        assert record["application_deadline"] is None
        assert record["degree_level"] is None
        assert all(r["verified"] is False for r in record["requirements"])

    def test_tuition_free_detected(self):
        record = extract_program_record(
            "MSc Computer Science. There is no tuition fee for this programme.", "https://x.edu/p")
        assert record["annual_tuition"] == 0.0

    def test_usd_and_gbp_tuition(self):
        usd = extract_program_record("Master of Science. Tuition fee is $45,000 per year.",
                                     "https://x.edu/p")
        assert usd["annual_tuition"] == 45000
        assert usd["currency"] == "USD"

        gbp = extract_program_record("Master of Science. Tuition fee is £24,000 per year.",
                                     "https://x.edu/p")
        assert gbp["annual_tuition"] == 24000
        assert gbp["currency"] == "GBP"

    def test_two_one_degree_maps_to_gpa(self):
        record = extract_program_record(
            "MSc Computer Science. Applicants need an upper second class (2:1) degree.",
            "https://x.edu/p")
        cgpa = next((r for r in record["requirements"] if r["kind"] == "min_cgpa"), None)
        assert cgpa is not None and cgpa["numeric_value"] == 3.0

    def test_work_experience_extracted_as_preferred(self):
        record = extract_program_record(
            "Master of Science. Applicants need 2 years of relevant work experience.",
            "https://x.edu/p")
        work = next((r for r in record["requirements"] if r["kind"] == "work_experience"), None)
        assert work is not None
        assert work["priority"] == "preferred"

    def test_data_quality_is_always_needs_verification(self):
        record = extract_program_record(SAMPLE_PAGE, "https://example.edu/msc-cs")
        assert record["data_quality"] == "needs_verification"
        assert record["source_type"] == "web_extraction"
        assert record["official_program_url"] == "https://example.edu/msc-cs"
        assert record["last_verified"]

    def test_discover_program_reports_fetch_failure_gracefully(self, monkeypatch):
        def boom(url, timeout=20.0):
            raise OSError("network disabled in tests")

        monkeypatch.setattr("app.services.discovery.fetch_text", boom)
        result = discover_program("https://example.edu/msc-cs")
        assert result["ok"] is False
        assert "fetch_failed" in result["error"]
