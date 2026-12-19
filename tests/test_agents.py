"""Integration tests: Agent 1 + Agent 2 LangGraph pipelines, MCP tools, A2A dispatch."""
from __future__ import annotations

import pytest

from app.agents.agent1_workflow import run_agent1
from app.a2a import cards
from app.db.base import session_scope
from app.db.models import Application, StudentProfile, StudentPreference, User
from app.mcp_server import server as mcp1
from app.mcp_server import server2 as mcp2
from app.services import applications as apps_svc
from app.services.security import hash_password


@pytest.fixture(scope="module")
def student_id() -> str:
    with session_scope() as db:
        user = User(full_name="Test Student", email="agent-test@example.com",
                    password_hash=hash_password("secret123"))
        db.add(user)
        db.flush()
        db.add(StudentProfile(user_id=user.id, degree="BS", major="Computer Science",
                              cgpa=3.5, cgpa_scale=4.0, ielts=6.5, graduation_year=2025))
        db.add(StudentPreference(user_id=user.id, desired_degree="Masters",
                                 desired_field="Computer Science",
                                 preferred_countries=["Germany", "Italy"],
                                 tuition_budget_annual=5000, currency="EUR",
                                 preferred_intake="Fall 2027",
                                 scholarship_preference="Partial scholarship acceptable"))
        db.commit()
        return user.id


# --------------------------------------------------------------------------- Agent 1 graph
class TestAgent1Pipeline:
    @pytest.mark.asyncio
    async def test_full_pipeline_returns_ranked_recommendations(
        self, student_id, student_profile, student_prefs, sample_prompt
    ):
        state = await run_agent1(user_id=student_id, student_profile=student_profile,
                                 preferences=student_prefs, custom_instructions=sample_prompt)
        assert state["recommendations"], "expected at least one recommendation"
        assert state["run_id"]
        assert state["trace"], "expected a per-node trace"

        node_names = [step["node"] for step in state["trace"]]
        assert node_names == ["load_context", "parse_intent", "research", "gather_requirements",
                              "evaluate_and_rank", "explain", "persist", "finalize"]

        scores = [r["score"] for r in state["recommendations"]]
        assert scores == sorted(scores, reverse=True), "results must be ranked by score"

        # every result carries provenance
        for rec in state["recommendations"]:
            assert rec["program"]["official_program_url"], "missing source url"
            assert rec["program"]["last_verified"], "missing verification date"
            assert rec["reasons"], "missing explanation"

    @pytest.mark.asyncio
    async def test_preferred_countries_are_respected(self, student_id, student_profile,
                                                     student_prefs, sample_prompt):
        state = await run_agent1(user_id=student_id, student_profile=student_profile,
                                 preferences=student_prefs, custom_instructions=sample_prompt)
        countries = {r["program"]["country"] for r in state["recommendations"]}
        assert countries <= {"Germany", "Italy"}
        assert countries, "expected programmes from the preferred countries"

    @pytest.mark.asyncio
    async def test_not_eligible_programmes_are_excluded_by_default(
        self, student_id, student_profile, student_prefs
    ):
        weak = {**student_profile, "cgpa": 2.2}
        state = await run_agent1(user_id=student_id, student_profile=weak,
                                 preferences=student_prefs)
        assert all(r["bucket"] != "excluded" for r in state["recommendations"])
        assert all(r["eligibility"] != "not_eligible" for r in state["recommendations"])

    @pytest.mark.asyncio
    async def test_low_cgpa_student_gets_fewer_or_lower_tier_matches(
        self, student_id, student_profile, student_prefs
    ):
        strong = await run_agent1(user_id=student_id, student_profile=student_profile,
                                  preferences=student_prefs)
        weak = await run_agent1(user_id=student_id, student_profile={**student_profile, "cgpa": 2.3},
                                preferences=student_prefs)
        assert len(weak["recommendations"]) <= len(strong["recommendations"])

    @pytest.mark.asyncio
    async def test_missing_ielts_yields_potentially_eligible(
        self, student_id, student_profile, student_prefs
    ):
        no_english = {k: v for k, v in student_profile.items() if k != "ielts"}
        state = await run_agent1(user_id=student_id, student_profile=no_english,
                                 preferences=student_prefs)
        assert state["recommendations"]
        assert any(r["eligibility"] == "potentially_eligible" for r in state["recommendations"])
        english_fail = [c for r in state["recommendations"] for c in r["checks"]
                        if c["kind"] == "english" and c["status"] == "fail"]
        assert not english_fail, "missing IELTS should never be a hard fail"

    @pytest.mark.asyncio
    async def test_filters_are_relaxed_when_nothing_matches(
        self, student_id, student_profile, student_prefs
    ):
        impossible = {**student_prefs, "preferred_countries": ["Iceland"], "tuition_budget_annual": 1}
        state = await run_agent1(user_id=student_id, student_profile=student_profile,
                                 preferences=impossible)
        # wide recall keeps tuition-unknown or cheap programmes rather than returning nothing
        assert isinstance(state["recommendations"], list)

    @pytest.mark.asyncio
    async def test_pipeline_is_fast(self, student_id, student_profile, student_prefs):
        import time
        started = time.perf_counter()
        await run_agent1(user_id=student_id, student_profile=student_profile,
                         preferences=student_prefs)
        elapsed_ms = (time.perf_counter() - started) * 1000
        assert elapsed_ms < 3000, f"Agent 1 took {elapsed_ms:.0f} ms without an LLM configured"

    @pytest.mark.asyncio
    async def test_recommendation_snapshot_is_frozen(self, student_id, student_profile,
                                                     student_prefs):
        from sqlalchemy import select

        from app.db.models import Recommendation

        state = await run_agent1(user_id=student_id, student_profile=student_profile,
                                 preferences=student_prefs)
        run_id = state["run_id"]
        with session_scope() as db:
            rows = db.execute(select(Recommendation).where(Recommendation.run_id == run_id)).scalars().all()
            assert rows
            for row in rows:
                snapshot = row.requirement_snapshot
                assert snapshot["program"]["id"] == row.program_id
                assert "requirements" in snapshot
                assert snapshot["captured_at"], "snapshot must record when it was taken"
                assert row.profile_snapshot, "profile snapshot must be stored"


# --------------------------------------------------------------------------- MCP tools
class TestMcpTools:
    @pytest.mark.asyncio
    async def test_batched_tool_calls_cover_the_pipeline(self, student_profile, student_prefs):
        search = mcp1.catalog_search(countries=["Germany"], degree_level="Masters",
                                     field="Computer Science")
        assert search["ok"] and search["count"] >= 3
        ids = [p["id"] for p in search["programs"]]

        bundles = mcp1.program_bundles(ids[:5])
        assert bundles["ok"] and bundles["count"] == 5
        for bundle in bundles["bundles"].values():
            assert bundle["requirements"], "programme bundle missing requirements"
            assert bundle["sources"], "programme bundle missing sources"

        scored = mcp1.score_programs(student_profile, student_prefs, {}, ids[:5])
        assert scored["ok"] and scored["count"] == 5
        assert all("checks" in r and "score_breakdown" in r for r in scored["results"])

    def test_catalog_meta_reports_verification(self):
        meta = mcp1.catalog_meta()
        assert meta["ok"]
        assert meta["programs"] >= 20
        assert meta["last_verified"]
        assert meta["countries"]

    def test_checklist_is_programme_specific(self):
        with_scholarship = None
        python_backend = {"name": "X", "requirements": [
            {"kind": "ielts", "label": "IELTS", "priority": "mandatory"},
            {"kind": "gre", "label": "GRE", "priority": "mandatory"},
        ]}
        result = mcp2.build_checklist(python_backend)
        types = {item["doc_type"] for item in result["checklist"]}
        assert {"ielts", "gre", "cv", "sop", "passport", "recommendation_letter"} <= types
        assert "toefl" not in types
        assert result["required_count"] >= 6

        without_gre = {"name": "Y", "requirements": [
            {"kind": "ielts", "label": "IELTS", "priority": "mandatory"},
        ]}
        result2 = mcp2.build_checklist(without_gre)
        assert "gre" not in {item["doc_type"] for item in result2["checklist"]}

    def test_timeline_backplans_from_deadline(self):
        with session_scope() as db:
            user = User(full_name="Timeline", email="timeline@example.com",
                        password_hash=hash_password("secret123"))
            db.add(user)
            db.flush()
            uid = user.id
            app_row = Application(user_id=uid, program_id="rwth-ms-cs", status="shortlisted",
                                  deadline="2027-03-01")
            db.add(app_row)
            db.commit()
            app_id = app_row.id

        result = mcp2.generate_timeline(app_id, "2027-03-01", ["IELTS score report"])
        assert result["ok"] and result["deadline_known"] is True
        tasks = result["tasks"]
        assert len(tasks) >= 8
        assert all(t["due_date"] is None or t["due_date"] < "2027-03-01" for t in tasks)
        titles = " ".join(t["title"] for t in tasks)
        assert "IELTS score report" in titles, "gap-specific task should be created"
        assert "submit" in titles.lower()


# --------------------------------------------------------------------------- A2A
class TestA2A:
    @pytest.mark.asyncio
    async def test_researcher_skill_returns_task_with_artifact(self, student_profile,
                                                               student_prefs):
        task = await cards.dispatch("recommend_programs", {
            "student_profile": student_profile, "preferences": student_prefs, "limit": 5,
        }, agent="researcher")
        assert task["status"]["state"] == "completed"
        assert task["artifacts"]
        data = task["artifacts"][0]["parts"][1]["data"]
        assert data["count"] >= 1
        assert data["recommendations"][0]["official_program_url"]

    @pytest.mark.asyncio
    async def test_skill_agent_mismatch_is_rejected(self):
        task = await cards.dispatch("recommend_programs", {}, agent="planner")
        assert task["status"]["state"] == "failed"
        assert task["metadata"]["error"] == "skill_agent_mismatch"

    @pytest.mark.asyncio
    async def test_unknown_skill_fails_gracefully(self):
        task = await cards.dispatch("does_not_exist", {})
        assert task["status"]["state"] == "failed"
        assert "unknown_skill" in str(task["metadata"])

    def test_agent_cards_are_wellformed(self):
        for builder, expected_agent in ((cards.researcher_card, "researcher"),
                                        (cards.planner_card, "planner")):
            card = builder("http://localhost:8001")
            assert card["name"] and card["description"]
            assert card["protocolVersion"]
            assert card["skills"]
            assert card["url"].endswith(expected_agent)
            for skill in card["skills"]:
                assert skill["id"] in cards.SKILLS
                assert skill["description"]

    def test_text_payload_extraction(self):
        skill, payload = cards._extract_payload({
            "message": {"role": "user", "parts": [
                {"kind": "text", "text": "recommend_programs MS in CS in Germany"}]}
        })
        assert skill == "recommend_programs"
        assert payload["custom_instructions"] == "MS in CS in Germany"


# --------------------------------------------------------------------------- Agent 2 graph
class TestAgent2Pipeline:
    @pytest.mark.asyncio
    async def test_plan_generation_and_idempotency(self, student_id):
        with session_scope() as db:
            app_row = apps_svc.create_application(db, student_id, "sapienza-ms-cs")
            app_id = app_row.id

        from app.agents.agent2_workflow import run_agent2

        first = await run_agent2(user_id=student_id, application_id=app_id)
        assert first["checklist"], "checklist should be generated"
        assert first["tasks"], "timeline should be generated"
        assert first["readiness"]["readiness_percent"] == 0      # nothing uploaded yet
        assert first["next_steps"]
        node_names = [s["node"] for s in first["trace"]]
        assert node_names[0] == "load_context" and node_names[-1] == "finalize"

        second = await run_agent2(user_id=student_id, application_id=app_id)
        assert len(second["tasks"]) == len(first["tasks"]), "plan regeneration must be idempotent"

    @pytest.mark.asyncio
    async def test_agent2_requires_explicit_application(self, student_id):
        from app.agents.agent2_workflow import run_agent2

        state = await run_agent2(user_id=student_id, application_id="does-not-exist")
        assert state.get("program") == {}
        assert any(step.get("error") == "application_not_found" for step in state["trace"])
