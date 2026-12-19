"""End-to-end API tests through FastAPI's TestClient."""
from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def auth(client: TestClient) -> dict[str, str]:
    email = f"flow-{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post("/api/auth/register",
                       json={"full_name": "Flow Tester", "email": email, "password": "secret123"})
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# --------------------------------------------------------------------------- health / auth
class TestHealthAndAuth:
    def test_health_reports_subsystems(self, client):
        body = client.get("/health").json()
        assert body["status"] == "ok"
        assert body["catalog"]["programs"] >= 20
        assert "llm" in body and "mcp" in body and "a2a" in body

    def test_register_rejects_duplicate_email(self, client):
        payload = {"full_name": "Dup", "email": "dup@example.com", "password": "secret123"}
        assert client.post("/api/auth/register", json=payload).status_code == 201
        assert client.post("/api/auth/register", json=payload).status_code == 409

    def test_login_rejects_bad_password(self, client):
        resp = client.post("/api/auth/login",
                           json={"email": "dup@example.com", "password": "wrong-password"})
        assert resp.status_code == 401

    def test_protected_route_requires_token(self, client):
        assert client.get("/api/profile").status_code == 401
        assert client.get("/api/dashboard").status_code == 401

    def test_invalid_token_is_rejected(self, client):
        resp = client.get("/api/profile", headers={"Authorization": "Bearer not-a-real-token"})
        assert resp.status_code == 401


# --------------------------------------------------------------------------- profile
class TestProfile:
    def test_profile_starts_empty_with_low_completion(self, client, auth):
        body = client.get("/api/profile", headers=auth).json()
        assert body["profile"]["cgpa"] is None
        assert body["completion"]["percent"] < 50

    def test_profile_update_raises_completion(self, client, auth):
        client.put("/api/profile", headers=auth, json={
            "degree": "BS", "major": "Computer Science", "cgpa": 3.5, "cgpa_scale": 4.0,
            "graduation_year": 2025, "ielts": 6.5})
        client.put("/api/profile/preferences", headers=auth, json={
            "desired_degree": "Masters", "desired_field": "Computer Science",
            "preferred_countries": ["Germany", "Italy"], "preferred_intake": "Fall 2027",
            "tuition_budget_annual": 5000, "currency": "EUR",
            "scholarship_preference": "Partial scholarship acceptable"})
        body = client.get("/api/profile", headers=auth).json()
        # academic + preferences filled: comfortably past the "can run a useful search" bar
        assert body["completion"]["percent"] >= 70
        assert "cgpa" not in body["completion"]["missing"]
        assert body["profile"]["cgpa"] == 3.5
        assert body["preferences"]["preferred_countries"] == ["Germany", "Italy"]

    def test_invalid_cgpa_is_rejected(self, client, auth):
        resp = client.put("/api/profile", headers=auth, json={"cgpa": -1})
        assert resp.status_code == 422

    def test_invalid_ielts_is_rejected(self, client, auth):
        resp = client.put("/api/profile", headers=auth, json={"ielts": 12})
        assert resp.status_code == 422


# --------------------------------------------------------------------------- research
class TestResearch:
    def test_search_returns_cards(self, client, auth, sample_prompt):
        resp = client.post("/api/research/search", headers=auth,
                           json={"custom_instructions": sample_prompt, "limit": 8})
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["recommendations"], "expected recommendations"
        assert body["duration_ms"] < 5000
        card = body["recommendations"][0]
        assert card["program"]["name"]
        assert card["university"]["name"]
        assert card["recommendation"]["checks"]
        assert card["recommendation"]["reasons"]
        assert card["recommendation"]["score_breakdown"]

    def test_search_is_reproducible_in_order(self, client, auth, sample_prompt):
        first = client.post("/api/research/search", headers=auth,
                            json={"custom_instructions": sample_prompt, "limit": 8}).json()
        second = client.post("/api/research/search", headers=auth,
                             json={"custom_instructions": sample_prompt, "limit": 8}).json()
        first_ids = [c["program"]["id"] for c in first["recommendations"]]
        second_ids = [c["program"]["id"] for c in second["recommendations"]]
        assert first_ids == second_ids

    def test_latest_run_matches_last_search(self, client, auth, sample_prompt):
        run = client.post("/api/research/search", headers=auth,
                          json={"custom_instructions": sample_prompt}).json()
        latest = client.get("/api/research/runs/latest", headers=auth).json()
        assert latest["run_id"] == run["run_id"]

    def test_override_filters_apply(self, client, auth):
        body = client.post("/api/research/search", headers=auth,
                           json={"override_countries": ["Poland"], "limit": 10,
                                 "custom_instructions": None}).json()
        countries = {c["program"]["country"] for c in body["recommendations"]}
        assert countries <= {"Poland"}

    def test_eligibility_endpoint_for_any_programme(self, client, auth):
        body = client.get("/api/recommendations/eligibility/tudelft-ms-cs", headers=auth).json()
        assert body["eligibility"] in ("eligible", "potentially_eligible", "not_eligible")
        assert body["checks"]
        assert "cost" in body and body["cost"]["living_is_estimate"] is True

    def test_program_detail_includes_sources(self, client):
        body = client.get("/api/catalog/programs/rwth-ms-cs").json()
        assert body["program"]["official_program_url"]
        assert body["sources"], "programme detail must expose its evidence ledger"
        assert body["requirements"] and body["scholarships"]

    def test_unknown_programme_is_404(self, client):
        assert client.get("/api/catalog/programs/nope").status_code == 404


# --------------------------------------------------------------------------- saved / excluded
class TestSavedPrograms:
    def test_save_and_list(self, client, auth):
        resp = client.post("/api/saved/rwth-ms-cs", headers=auth)
        assert resp.status_code == 200
        saved = client.get("/api/saved", headers=auth).json()
        assert any(item["program"]["id"] == "rwth-ms-cs" for item in saved["items"])

    def test_saving_twice_is_idempotent(self, client, auth):
        client.post("/api/saved/rwth-ms-cs", headers=auth)
        client.post("/api/saved/rwth-ms-cs", headers=auth)
        saved = client.get("/api/saved", headers=auth).json()
        assert len([i for i in saved["items"] if i["program"]["id"] == "rwth-ms-cs"]) == 1

    def test_excluding_hides_from_recommendations(self, client, auth, sample_prompt):
        client.post("/api/excluded/sapienza-ms-cs", headers=auth)
        body = client.post("/api/research/search", headers=auth,
                           json={"custom_instructions": sample_prompt, "limit": 20}).json()
        ids = {c["program"]["id"] for c in body["recommendations"]}
        assert "sapienza-ms-cs" not in ids
        client.delete("/api/saved/sapienza-ms-cs", headers=auth)

    def test_unsave(self, client, auth):
        client.post("/api/saved/agh-ms-cs", headers=auth)
        resp = client.delete("/api/saved/agh-ms-cs", headers=auth)
        assert resp.json()["removed"] is True


# --------------------------------------------------------------------------- applications
class TestApplicationFlow:
    def test_plan_generation_creates_checklist_and_tasks(self, client, auth):
        created = client.post("/api/applications", headers=auth,
                              json={"program_id": "rwth-ms-cs"})
        assert created.status_code == 201
        app_id = created.json()["id"]

        plan = client.post(f"/api/applications/{app_id}/plan", headers=auth)
        assert plan.status_code == 200, plan.text
        detail = plan.json()
        assert detail["checklist"], "checklist should be generated"
        assert detail["tasks"], "timeline should be generated"
        assert detail["application"]["status"] == "preparing_documents"
        assert detail["application"]["plan_generated_at"]
        assert detail["next_steps"]

    def test_status_transitions_are_validated(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        bad = client.patch(f"/api/applications/{app_id}/status", headers=auth,
                           json={"status": "accepted"})
        assert bad.status_code == 400, "should not jump straight to accepted"

        ok = client.patch(f"/api/applications/{app_id}/status", headers=auth,
                          json={"status": "ready_to_apply"})
        assert ok.status_code == 200 and ok.json()["status"] == "ready_to_apply"

    def test_task_update_and_auto_progress(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        detail = client.get(f"/api/applications/{app_id}", headers=auth).json()
        task_id = detail["tasks"][0]["id"]
        resp = client.patch(f"/api/tasks/{task_id}", headers=auth, json={"status": "done"})
        assert resp.status_code == 200 and resp.json()["status"] == "done"

    def test_checklist_manual_status(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        detail = client.get(f"/api/applications/{app_id}", headers=auth).json()
        item = detail["checklist"][0]
        resp = client.patch(f"/api/checklist/{item['id']}", headers=auth,
                            json={"status": "will_provide_later"})
        assert resp.status_code == 200 and resp.json()["status"] == "will_provide_later"

    def test_gap_analysis_reports_disclaimer(self, client, auth):
        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        gaps = client.get(f"/api/applications/{app_id}/gaps", headers=auth).json()
        assert "does not verify" in gaps["disclaimer"].lower()

    def test_dashboard_aggregates_everything(self, client, auth):
        body = client.get("/api/dashboard", headers=auth).json()
        assert body["completion"]["percent"] >= 70
        assert body["saved_count"] >= 1
        assert body["applications_by_status"]
        assert body["document_count"] >= 0
        assert "user" in body


# --------------------------------------------------------------------------- SOP
class TestSop:
    def test_outline_is_programme_specific(self, client, auth):
        drafts = client.get("/api/sop/drafts", headers=auth)
        assert drafts.status_code == 200

        app_id = client.get("/api/applications", headers=auth).json()["items"][0]["application"]["id"]
        resp = client.post("/api/sop/generate", headers=auth, json={
            "application_id": app_id,
            "facts": {"motivation": "I want to build reliable ML systems.",
                      "projects": [{"title": "RAG chatbot", "description": "92% accuracy"}],
                      "achievements": ["Dean's Honour List"], "career_goal": "ML engineer"},
        })
        assert resp.status_code == 200, resp.text
        draft = resp.json()
        assert draft["outline"]
        assert any("RWTH" in s["purpose"] or "programme" in s["purpose"].lower()
                   for s in draft["outline"])
        assert "RAG chatbot" in draft["content"]
        assert draft["generator"] == "template"      # no LLM configured in tests

    def test_student_can_edit_and_approve(self, client, auth):
        draft = client.get("/api/sop/drafts", headers=auth).json()[0]
        resp = client.put(f"/api/sop/drafts/{draft['id']}", headers=auth,
                          json={"content": "My edited statement.", "approved": True})
        assert resp.status_code == 200
        assert resp.json()["content"] == "My edited statement."
        assert resp.json()["approved"] is True


# --------------------------------------------------------------------------- A2A surface
class TestA2AHttp:
    def test_agent_card_over_http(self, client):
        card = client.get("/a2a/agents/researcher/.well-known/agent-card.json").json()
        assert card["name"]
        assert any(s["id"] == "recommend_programs" for s in card["skills"])

    def test_message_send_rpc(self, client):
        resp = client.post("/a2a/agents/researcher", json={
            "jsonrpc": "2.0", "id": "req-1", "method": "message/send",
            "params": {"metadata": {"skill": "catalog_meta", "payload": {}}},
        })
        body = resp.json()
        assert body["jsonrpc"] == "2.0" and body["id"] == "req-1"
        assert body["result"]["status"]["state"] == "completed"

    def test_tasks_get_and_cancel(self, client):
        resp = client.post("/a2a/agents/researcher", json={
            "jsonrpc": "2.0", "id": 1, "method": "message/send",
            "params": {"metadata": {"skill": "catalog_meta", "payload": {}}}}).json()
        task_id = resp["result"]["id"]

        fetched = client.post("/a2a/agents/researcher", json={
            "jsonrpc": "2.0", "id": 2, "method": "tasks/get", "params": {"id": task_id}}).json()
        assert fetched["result"]["id"] == task_id

        cancelled = client.post("/a2a/agents/researcher", json={
            "jsonrpc": "2.0", "id": 3, "method": "tasks/cancel", "params": {"id": task_id}}).json()
        assert cancelled["result"]["id"] == task_id

    def test_unknown_method_returns_rpc_error(self, client):
        body = client.post("/a2a/agents/researcher", json={
            "jsonrpc": "2.0", "id": 9, "method": "nope/nope", "params": {}}).json()
        assert body["error"]["code"] == -32601

    def test_unknown_agent_returns_404(self, client):
        assert client.post("/a2a/agents/unknown", json={}).status_code == 404

    def test_planner_skill_requires_application_id(self, client):
        body = client.post("/a2a/agents/planner", json={
            "jsonrpc": "2.0", "id": 4, "method": "message/send",
            "params": {"metadata": {"skill": "create_application_plan", "payload": {}}}}).json()
        assert body["result"]["status"]["state"] == "failed"
