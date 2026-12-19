"""Test configuration — isolated SQLite database + seeded catalog.

Environment is set BEFORE any app import so the engine binds to a temp file.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="studypath_test_"))
os.environ["STUDYPATH_DB_URL"] = f"sqlite:///{_TMP / 'test.db'}"
os.environ["STUDYPATH_UPLOAD_DIR"] = str(_TMP / "uploads")
os.environ["STUDYPATH_LLM_API_KEY"] = ""
os.environ["STUDYPATH_ENABLE_LLM"] = "false"
os.environ["STUDYPATH_MCP_TRANSPORT"] = "inprocess"
os.environ["STUDYPATH_JWT_SECRET"] = "test-secret-key-at-least-32-bytes-long"

import pytest  # noqa: E402

from app.db.base import init_db  # noqa: E402
from app.services.catalog import seed_catalog  # noqa: E402

init_db()
seed_catalog()


@pytest.fixture(scope="session")
def student_profile() -> dict:
    """The example student from the blueprint: BS CS, 3.5 CGPA, IELTS 6.5."""
    return {
        "degree": "BS", "major": "Computer Science", "cgpa": 3.5, "cgpa_scale": 4.0,
        "graduation_year": 2025, "ielts": 6.5, "work_experience_years": 1.0,
    }


@pytest.fixture(scope="session")
def student_prefs() -> dict:
    return {
        "desired_degree": "Masters", "desired_field": "Computer Science",
        "preferred_countries": ["Germany", "Italy"], "preferred_intake": "Fall 2027",
        "tuition_budget_annual": 5000, "currency": "EUR",
        "scholarship_preference": "Partial scholarship acceptable", "needs_funding": False,
    }


@pytest.fixture(scope="session")
def sample_prompt() -> str:
    return (
        "I have completed my BS Computer Science with a 3.5 CGPA. I want to pursue an MS in "
        "Computer Science in Germany or Italy. My budget is around €5,000 per year, and I prefer "
        "universities offering scholarships."
    )
