"""Document pipeline tests: extraction, type detection, gaps, CV review, SOP."""
from __future__ import annotations

import io
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import documents as docs_svc


# --------------------------------------------------------------------------- fixtures
def make_pdf(text: str) -> bytes:
    """Create a real one-page PDF with the given text using PyMuPDF."""
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx(text: str) -> bytes:
    import docx

    d = docx.Document()
    for line in text.split("\n"):
        d.add_paragraph(line)
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def auth(client: TestClient) -> dict[str, str]:
    resp = client.post("/api/auth/register", json={
        "full_name": "Doc Tester", "email": f"docs-{uuid.uuid4().hex[:8]}@example.com",
        "password": "secret123"})
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# --------------------------------------------------------------------------- extraction
class TestExtraction:
    def test_pdf_text_is_extracted_and_type_detected(self, auth, client):
        pdf = make_pdf(
            "IELTS Academic Test Report Form\nCandidate: Ayesha Khan\n"
            "Overall Band Score 7.0\nListening 7.5 Reading 7.0")
        resp = client.post("/api/documents", headers=auth,
                           files={"file": ("ielts_result.pdf", pdf, "application/pdf")})
        assert resp.status_code == 201, resp.text
        doc = resp.json()
        assert doc["text_extractable"] is True
        assert doc["readability"] == "ok"
        assert doc["detected_type"] == "ielts"
        assert doc["extracted_facts"].get("ielts") == 7.0

    def test_docx_cv_is_detected_and_sections_found(self, auth, client):
        cv_text = (
            "CURRICULUM VITAE\nAyesha Khan\nayesha@example.com | +92 300 1234567 | github.com/ayesha\n"
            "EDUCATION\nBS Computer Science, NUST, 2021-2025\n"
            "PROJECTS\nRAG chatbot - built retrieval system over 10,000 documents, 92% accuracy\n"
            "TECHNICAL SKILLS\nPython, PyTorch, SQL\n"
            "EXPERIENCE\nSoftware Intern, Systems Ltd, 2024")
        docx_bytes = make_docx(cv_text)
        resp = client.post("/api/documents", headers=auth,
                           files={"file": ("my_cv.docx", docx_bytes,
                                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert resp.status_code == 201, resp.text
        doc = resp.json()
        assert doc["detected_type"] == "cv"
        sections = doc["extracted_facts"].get("sections", {})
        assert sections.get("education") and sections.get("projects") and sections.get("skills")

    def test_unreadable_pdf_is_reported_honestly(self, auth, client):
        import pymupdf

        d = pymupdf.open()
        d.new_page()          # blank page, no text
        data = d.tobytes()
        d.close()
        resp = client.post("/api/documents", headers=auth,
                           files={"file": ("blank.pdf", data, "application/pdf")})
        doc = resp.json()
        assert doc["text_extractable"] is False
        assert doc["readability"] in ("unreadable", "low")

    def test_declared_type_used_when_detection_is_unsure(self, auth, client):
        resp = client.post(
            "/api/documents", headers=auth,
            files={"file": ("misc.txt", b"Something unrelated to any category.", "text/plain")},
            data={"declared_type": "passport"},
        )
        assert resp.status_code == 201
        assert resp.json()["detected_type"] in ("passport", "other")

    def test_transcript_detection(self):
        found, confidence = docs_svc.detect_type(
            "Official Transcript: semester 1, credits 18, CGPA 3.62, grade point average", "x.pdf")
        assert found == "transcript"
        assert confidence > 0.3

    def test_recommendation_letter_detection(self):
        found, _ = docs_svc.detect_type(
            "Letter of Recommendation\n\nTo whom it may concern, I am writing to recommend", "l.pdf")
        assert found == "recommendation_letter"

    def test_sop_detection(self):
        found, _ = docs_svc.detect_type(
            "Statement of Purpose\nMy research interests lie in distributed systems", "s.pdf")
        assert found == "sop"


# --------------------------------------------------------------------------- CV review
class TestCvReview:
    def test_review_flags_missing_sections(self):
        review = docs_svc.review_cv("Ayesha Khan\nayesha@example.com\nI built things.")
        assert review["score"] < 80
        missing = set(review["missing_sections"])
        assert {"education", "skills"} & missing
        kinds = {s["area"] for s in review["suggestions"]}
        assert "structure" in kinds

    def test_review_rewards_complete_cv(self):
        text = (
            "Ayesha Khan\nayesha@example.com | github.com/ayesha\n"
            "EDUCATION\nBS Computer Science, NUST, 2021-2025\n"
            "EXPERIENCE\nIntern, Systems Ltd, 2024: reduced latency by 40% for 5,000 users\n"
            "PROJECTS\nRAG chatbot - 92% accuracy over 10,000 documents\n"
            "SKILLS\nPython, PyTorch, SQL\n"
            "AWARDS\nDean's Honour List 2024"
        )
        review = docs_svc.review_cv(text)
        assert review["score"] >= 80
        assert review["missing_sections"] == []
        assert review["word_count"] > 0

    def test_review_never_invents_content(self):
        review = docs_svc.review_cv("Ayesha Khan\nayesha@example.com")
        for suggestion in review["suggestions"]:
            assert "your" not in suggestion["message"].lower() or "add" in suggestion["message"].lower()
        assert "does not invent" in review["note"].lower()

    def test_cv_review_endpoint(self, client, auth):
        docs = client.get("/api/documents", headers=auth).json()
        cv = next((d for d in docs if d["detected_type"] == "cv"), None)
        if cv is None:
            pytest.skip("no CV uploaded in this module")
        resp = client.get("/api/cv/review", headers=auth, params={"document_id": cv["id"]})
        assert resp.status_code == 200
        assert 0 <= resp.json()["score"] <= 100

    def test_cv_review_rejects_unreadable_document(self, client, auth):
        docs = client.get("/api/documents", headers=auth).json()
        blank = next((d for d in docs if not d["text_extractable"]), None)
        if blank is None:
            pytest.skip("no unreadable document uploaded")
        resp = client.get("/api/cv/review", headers=auth, params={"document_id": blank["id"]})
        assert resp.status_code == 400


# --------------------------------------------------------------------------- gap analysis
class TestGapAnalysis:
    def test_upload_transitions_checklist_item(self, client, auth):
        """Documents are account-level: removing the IELTS file must flip the
        checklist row back to missing, and re-uploading must satisfy it again."""
        app_resp = client.post("/api/applications", headers=auth,
                               json={"program_id": "sapienza-ms-cs"})
        app_id = app_resp.json()["id"]
        client.post(f"/api/applications/{app_id}/plan", headers=auth)

        # remove any IELTS file so the gap is visible
        for doc in client.get("/api/documents", headers=auth).json():
            if doc["detected_type"] == "ielts":
                client.delete(f"/api/documents/{doc['id']}", headers=auth)
        client.post(f"/api/applications/{app_id}/plan", headers=auth)

        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        ielts = next(i for i in gaps["items"] if i["doc_type"] == "ielts")
        assert ielts["status"] == "missing"
        assert ielts["matched_document"] is None

        # now upload the score report and re-analyse
        pdf = make_pdf(
            "IELTS Academic Test Report Form\n"
            "Candidate Name: Ayesha Khan\nOverall Band Score 7.0\n"
            "Listening 7.5  Reading 7.0  Writing 6.5  Speaking 6.5\n"
            "Test Date: 12 October 2026   Test Report Form Number: 26AB123456")
        client.post("/api/documents", headers=auth,
                    files={"file": ("ielts_score.pdf", pdf, "application/pdf")})
        client.post(f"/api/applications/{app_id}/plan", headers=auth)

        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        ielts = next(i for i in gaps["items"] if i["doc_type"] == "ielts")
        assert ielts["status"] == "uploaded"
        assert ielts["matched_document"]["filename"].endswith(".pdf")

    def test_readiness_percent_increases(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        assert gaps["readiness_percent"] > 0
        assert gaps["ready"] >= 1
        assert gaps["required_total"] >= 5

    def test_optional_documents_do_not_count_as_required(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        for item in gaps["items"]:
            if not item["required"]:
                assert item["doc_type"] not in [a["doc_type"] for a in gaps["attention"]]

    def test_not_applicable_marks_item_satisfied(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        detail = client.get(f"/api/applications/{app_id}", headers=auth).json()
        item = next(c for c in detail["checklist"] if c["doc_type"] in ("passport", "cv"))
        client.patch(f"/api/checklist/{item['id']}", headers=auth,
                     json={"status": "not_applicable", "note": "Will provide at the visa stage"})
        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        updated = next(i for i in gaps["items"] if i["doc_type"] == item["doc_type"])
        assert updated["status"] == "not_applicable"

    def test_deleting_document_reverts_checklist(self, client, auth):
        docs = client.get("/api/documents", headers=auth).json()
        pdf = next(d for d in docs if d["detected_type"] == "ielts")
        client.delete(f"/api/documents/{pdf['id']}", headers=auth)
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        ielts = next(i for i in gaps["items"] if i["doc_type"] == "ielts")
        assert ielts["status"] == "missing"


    def test_unreadable_document_needs_review(self, client, auth):
        """Unreadable uploads must not satisfy required checklist items."""
        app_resp = client.post(
            "/api/applications",
            headers=auth,
            json={"program_id": "sapienza-ms-cs"},
        )
        app_id = app_resp.json()["id"]

        # Generate the application's document checklist.
        client.post(f"/api/applications/{app_id}/plan", headers=auth)

        # Create a blank PDF that cannot provide readable text.
        import pymupdf

        pdf_doc = pymupdf.open()
        pdf_doc.new_page()
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        # Upload it as an IELTS document.
        upload = client.post(
            "/api/documents",
            headers=auth,
            files={"file": ("unreadable_ielts.pdf", pdf_bytes, "application/pdf")},
            data={"declared_type": "ielts"},
        )
        assert upload.status_code == 201, upload.text
        assert upload.json()["readability"] == "unreadable"

        # Re-run the plan so checklist statuses synchronize.
        client.post(f"/api/applications/{app_id}/plan", headers=auth)

        gaps = client.get(
            f"/api/applications/{app_id}/gaps",
            headers=auth,
        ).json()

        ielts = next(item for item in gaps["items"] if item["doc_type"] == "ielts")

        assert ielts["status"] == "needs_review"
        assert ielts["readable"] is False
        assert any(
            item["doc_type"] == "ielts"
            and item["reason"] == "Uploaded file is hard to read"
            for item in gaps["attention"]
        )


# --------------------------------------------------------------------------- SOP
class TestSopGeneration:
    def test_outline_targets_selected_programme(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        resp = client.post("/api/sop/generate", headers=auth, json={
            "application_id": app_id,
            "facts": {"motivation": "Reliable ML systems", "projects": [], "achievements": [],
                      "career_goal": "ML engineer"}})
        draft = resp.json()
        joined = " ".join(s["purpose"] for s in draft["outline"])
        assert "Sapienza" in joined or "programme" in joined.lower()
        assert len(draft["outline"]) >= 5

    def test_missing_facts_become_placeholders_not_inventions(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        resp = client.post("/api/sop/generate", headers=auth,
                           json={"application_id": app_id, "facts": {}})
        content = resp.json()["content"]
        assert "[" in content and "]" in content
        lower = content.lower()
        for invented in ("google", "microsoft", "harvard", "first class"):
            assert invented not in lower

    def test_download_returns_file(self, client, auth):
        docs = client.get("/api/documents", headers=auth).json()
        if not docs:
            pytest.skip("no documents")
        resp = client.get(f"/api/documents/{docs[0]['id']}/download", headers=auth)
        assert resp.status_code == 200
        assert len(resp.content) > 0
