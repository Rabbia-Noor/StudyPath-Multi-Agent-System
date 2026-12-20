"""Seed a complete demo account so the app is populated the moment you open it.

    python scripts/seed_demo.py

Creates:
  demo@studypath.app / demo1234
  - a filled student profile (BS Computer Science, 3.5 CGPA, IELTS 6.5)
  - preferences (Germany + Italy, EUR 5,000, Fall 2027)
  - one Agent 1 research run with persisted recommendations
  - two saved programmes
  - one full Agent 2 application plan (checklist + timeline)
  - a couple of sample documents (real PDF/DOCX) so readiness is non-zero
  - one SOP draft

Re-running is safe: existing demo data is reused, not duplicated.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import asyncio  # noqa: E402

from app.agents.agent1_workflow import run_agent1  # noqa: E402
from app.agents.agent2_workflow import run_agent2  # noqa: E402
from app.db.base import init_db, session_scope  # noqa: E402
from app.db.models import RecommendationRun  # noqa: E402
from app.services import applications as apps_svc  # noqa: E402
from app.services import documents as docs_svc  # noqa: E402
from app.services import sop as sop_svc  # noqa: E402
from app.services import users as users_svc  # noqa: E402
from app.services.catalog import seed_catalog  # noqa: E402

EMAIL = "demo@studypath.app"
PASSWORD = "demo1234"

PROFILE = {
    "degree": "BS", "major": "Computer Science", "university_name": "NUST, Islamabad",
    "cgpa": 3.5, "cgpa_scale": 4.0, "graduation_year": 2025,
    "specialization": "Machine learning, databases, algorithms",
    "ielts": 6.5, "work_experience_years": 1.0,
    "research_experience": "Final-year thesis on retrieval-augmented generation; one workshop paper.",
}
PREFS = {
    "desired_degree": "Masters", "desired_field": "Computer Science",
    "preferred_countries": ["Germany", "Italy"], "preferred_intake": "Fall 2027",
    "tuition_budget_annual": 5000, "currency": "EUR", "living_budget_annual": 9000,
    "scholarship_preference": "Partial scholarship acceptable", "needs_funding": False,
}
PROMPT = ("I have completed my BS Computer Science with a 3.5 CGPA. I want to pursue an MS in "
          "Computer Science in Germany or Italy. My budget is around €5,000 per year, and I prefer "
          "universities offering scholarships.")


def _pdf(text: str) -> bytes:
    import pymupdf
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 96), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _docx(text: str) -> bytes:
    import docx
    d = docx.Document()
    for line in text.split("\n"):
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


async def main() -> None:
    init_db()
    seed_catalog()

    # ---- account
    with session_scope() as db:
        user = users_svc.get_user_by_email(db, EMAIL)
        if user is None:
            user = users_svc.register_user(db, "Ayesha Khan", EMAIL, PASSWORD)
        user_id = user.id

        users_svc.update_profile(db, user_id, PROFILE)
        users_svc.update_preferences(db, user_id, PREFS)
        users_svc.update_profile(db, user_id, {"custom_instructions": PROMPT})

    print(f"Account:  {EMAIL} / {PASSWORD}")

    # ---- documents (idempotent by filename)
    uploads = {
        "ielts_score_report.pdf": _pdf(
            "IELTS Academic Test Report Form\n"
            "Candidate Name: Ayesha Khan\nDate of Birth: 14 March 2003\n"
            "Overall Band Score 6.5\nListening 7.0  Reading 6.5  Writing 6.5  Speaking 6.0\n"
            "Test Date: 12 October 2026\nTest Report Form Number: 26AB123456"),
        "transcript_nust.pdf": _pdf(
            "Official Academic Transcript\nNational University of Sciences and Technology\n"
            "Programme: BS Computer Science\nSemester 1: credits 18, GPA 3.42\n"
            "Semester 8: credits 18, GPA 3.61\nCumulative Grade Point Average (CGPA): 3.50 / 4.00\n"
            "Date of award: June 2025"),
        "ayesha_khan_cv.docx": _docx(
            "CURRICULUM VITAE\nAyesha Khan\nayesha@example.com | +92 300 1234567 | "
            "github.com/ayeshakhan\n\nEDUCATION\nBS Computer Science, NUST, 2021-2025, CGPA 3.50\n\n"
            "PROJECTS\nRAG chatbot - retrieval system over 10,000 documents, 92% answer accuracy\n"
            "Campus timetable optimiser - reduced conflicts by 40% for 5,000 students\n\n"
            "EXPERIENCE\nSoftware Intern, Systems Ltd, 2024: built data pipelines in Python\n\n"
            "TECHNICAL SKILLS\nPython, PyTorch, SQL, Docker\n\n"
            "AWARDS\nDean's Honour List 2024"),
    }
    with session_scope() as db:
        existing = {d.filename for d in docs_svc.list_documents(db, user_id)}
        for filename, content in uploads.items():
            if filename in existing:
                continue
            ctype = ("application/pdf" if filename.endswith(".pdf")
                     else "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            docs_svc.store_document(db, user_id, filename, content, ctype)
    print(f"Documents: {len(uploads)} sample files (IELTS, transcript, CV)")

    # ---- Agent 1 run
    state = await run_agent1(user_id=user_id, student_profile=PROFILE, preferences=PREFS,
                             custom_instructions=PROMPT, limit=12)
    run_id = state["run_id"]
    parsed = state.get("parsed_intent") or {}
    with session_scope() as db:
        db.merge(RecommendationRun(
            id=run_id, user_id=user_id, custom_instructions=PROMPT,
            search_preferences=parsed.get("effective_preferences") or {},
            parsed_intent={k: v for k, v in parsed.items() if k != "effective_preferences"},
            candidates_considered=len(state.get("candidate_programs") or []),
            returned=len(state.get("recommendations") or []),
            duration_ms=sum(t["ms"] for t in state["trace"]),
            trace=state["trace"], status="completed"))
    print(f"Agent 1: {len(state['recommendations'])} recommendations "
          f"({sum(t['ms'] for t in state['trace'])} ms)")

    # ---- save two + build one application plan
    top = state["recommendations"][0]
    second = state["recommendations"][1] if len(state["recommendations"]) > 1 else top
    with session_scope() as db:
        for rec in (top, second):
            apps_svc.save_program(db, user_id, rec["program_id"])
            apps_svc.log(db, user_id, "api", "program_saved", {"program_id": rec["program_id"]})
    with session_scope() as db:
        app_row = apps_svc.create_application(db, user_id, top["program_id"])
        app_id = app_row.id
    await run_agent2(user_id=user_id, application_id=app_id)
    with session_scope() as db:
        app_row = db.get(type(app_row), app_id)
        from datetime import datetime, timezone
        app_row.plan_generated_at = datetime.now(timezone.utc)
        if app_row.status == "shortlisted":
            app_row.status = "preparing_documents"
        db.commit()
    print(f"Agent 2: application plan for {top['program']['name']} — {top['program']['university_name']}")

    # ---- SOP draft
    program = None
    with session_scope() as db:
        from app.services import catalog as catalog_svc
        program = catalog_svc.get_program(top["program_id"], db)
    facts = {
        "full_name": "Ayesha Khan", "degree": "BS", "major": "Computer Science", "cgpa": 3.5,
        "motivation": "I want to build retrieval systems that stay reliable when the underlying "
                      "data changes.",
        "projects": [{"title": "RAG chatbot",
                      "description": "built a retrieval system over 10,000 documents reaching 92% "
                                     "answer accuracy"}],
        "achievements": ["Dean's Honour List 2024"],
        "career_goal": "Work as a machine-learning engineer on production retrieval systems.",
    }
    result = await sop_svc.generate_draft(program, facts)
    with session_scope() as db:
        from app.db.models import SopDraft
        already = db.query(SopDraft).filter(SopDraft.user_id == user_id).first()
        if already is None:
            db.add(SopDraft(user_id=user_id, application_id=app_id,
                            title=f"Statement of Purpose — {program['name']}",
                            outline=result["outline"], content=result["content"],
                            input_facts=facts, generator=result["generator"]))
            db.commit()
    with session_scope() as db:
        apps_svc.log(db, user_id, "agent2", "application_plan_generated",
                     {"program_id": top["program_id"], "application_id": app_id})
        for filename in uploads:
            apps_svc.log(db, user_id, "api", "document_uploaded", {"filename": filename})
        apps_svc.log(db, user_id, "agent1", "research_completed",
                     {"run_id": run_id, "returned": len(state["recommendations"])})
    print("SOP: one draft with a programme-specific outline")
    print("\nDemo data ready. Open the Streamlit app and sign in with the credentials above.")


if __name__ == "__main__":
    asyncio.run(main())
