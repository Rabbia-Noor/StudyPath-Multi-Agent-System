"""A2A (Agent-to-Agent) layer — agent cards and JSON-RPC 2.0 handlers.

Implements the subset of the A2A protocol that matters for this project:

  GET  /.well-known/agent-card.json      → AgentCard describing skills & transports
  POST /                                 → JSON-RPC 2.0
        message/send    run a skill, return a Task with artifacts
        tasks/get       fetch a stored task by id
        tasks/cancel    cancel a task

Exposed agents:
  studypath-researcher  (Agent 1 — research, eligibility, ranking)
  studypath-planner     (Agent 2 — application planning)

The same skills are also callable in-process (`dispatch`), so the FastAPI/MCP
layers can reuse them without HTTP.
"""
from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from app.config import settings

A2A_PROTOCOL_VERSION = "0.2"


# --------------------------------------------------------------------------- cards
def researcher_card(base_url: str | None = None) -> dict[str, Any]:
    base = (base_url or settings.a2a_url).rstrip("/")
    return {
        "name": "StudyPath University Researcher",
        "description": (
            "Researches study-abroad programmes, checks a student's eligibility against "
            "published requirements, and returns ranked, evidence-backed recommendations."
        ),
        "url": f"{base}/agents/researcher",
        "protocolVersion": A2A_PROTOCOL_VERSION,
        "version": "1.0.0",
        "provider": {"organization": "StudyPath", "url": base},
        "capabilities": {"streaming": False, "pushNotifications": False,
                         "stateTransitionHistory": True},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {
                "id": "recommend_programs",
                "name": "Recommend programmes",
                "description": ("Given a student profile, preferences and optional free-text "
                                "instructions, return ranked recommendations with eligibility, "
                                "cost estimates, scholarships and source links."),
                "tags": ["research", "eligibility", "ranking", "scholarships"],
                "examples": ["Find MS Computer Science programmes in Germany under EUR 5000"],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            },
            {
                "id": "check_eligibility",
                "name": "Check eligibility for one programme",
                "description": "Evaluate one programme against a student profile.",
                "tags": ["eligibility"],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            },
            {
                "id": "catalog_meta",
                "name": "Catalog metadata",
                "description": "Countries, fields, degree levels and verification status of the catalog.",
                "tags": ["catalog"],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            },
        ],
    }


def planner_card(base_url: str | None = None) -> dict[str, Any]:
    base = (base_url or settings.a2a_url).rstrip("/")
    return {
        "name": "StudyPath Application Planner",
        "description": (
            "Builds a programme-specific application checklist, analyses document readiness, "
            "back-plans a deadline-driven timeline and recommends the next action."
        ),
        "url": f"{base}/agents/planner",
        "protocolVersion": A2A_PROTOCOL_VERSION,
        "version": "1.0.0",
        "provider": {"organization": "StudyPath", "url": base},
        "capabilities": {"streaming": False, "pushNotifications": False,
                         "stateTransitionHistory": True},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json"],
        "skills": [
            {
                "id": "create_application_plan",
                "name": "Create application plan",
                "description": ("Generate the checklist and timeline for one selected programme "
                                "and return document readiness plus next steps."),
                "tags": ["planning", "documents", "timeline"],
                "examples": ["Create an application plan for application <id>"],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            },
            {
                "id": "document_gap_analysis",
                "name": "Document gap analysis",
                "description": "Compare uploaded documents with the programme's required documents.",
                "tags": ["documents"],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            },
        ],
    }


# --------------------------------------------------------------------------- task store
_TASKS: dict[str, dict[str, Any]] = {}
_TASK_TTL = 3600


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _prune() -> None:
    cutoff = time.time() - _TASK_TTL
    for tid in [t for t, task in _TASKS.items() if task["_created"] < cutoff]:
        _TASKS.pop(tid, None)


def _task(state: str, task_id: str | None = None, *, message: str | None = None,
          artifacts: list[dict] | None = None, metadata: dict | None = None) -> dict[str, Any]:
    tid = task_id or uuid.uuid4().hex
    task: dict[str, Any] = {
        "id": tid,
        "contextId": tid,
        "status": {
            "state": state,
            "timestamp": _now_iso(),
            **({"message": {"role": "agent", "parts": [{"kind": "text", "text": message}],
                            "messageId": uuid.uuid4().hex}} if message else {}),
        },
        "artifacts": artifacts or [],
        "metadata": metadata or {},
        "kind": "task",
        "_created": time.time(),
    }
    _TASKS[tid] = task
    return task


def public_task(task: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in task.items() if not k.startswith("_")}


# --------------------------------------------------------------------------- skills
async def _skill_recommend_programs(payload: dict[str, Any]) -> tuple[dict, str]:
    from app.agents.agent1_workflow import run_agent1

    state = await run_agent1(
        user_id=payload.get("user_id", "a2a-client"),
        student_profile=payload.get("student_profile") or {},
        preferences=payload.get("preferences") or {},
        custom_instructions=payload.get("custom_instructions"),
        overrides=payload.get("overrides") or {},
        limit=int(payload.get("limit", 12)),
        use_llm=payload.get("use_llm"),
    )
    recs = state.get("recommendations") or []
    result = {
        "run_id": state.get("run_id"),
        "intent": {
            "countries": (state.get("parsed_intent") or {}).get("countries"),
            "degree": (state.get("parsed_intent") or {}).get("degree"),
            "field": (state.get("parsed_intent") or {}).get("field"),
            "budget": (state.get("parsed_intent") or {}).get("budget"),
            "conflicts": (state.get("parsed_intent") or {}).get("conflicts", []),
        },
        "notes": state.get("notes", []),
        "trace": state.get("trace", []),
        "count": len(recs),
        "recommendations": [
            {
                "program_id": r["program_id"],
                "programme": f"{r['program'].get('name')} — {r['program'].get('university_name')}",
                "country": r["program"].get("country"),
                "eligibility": r["eligibility"],
                "bucket": r["bucket"],
                "score": r["score"],
                "estimated_annual_cost": r.get("estimated_annual_cost"),
                "currency": r.get("cost_currency"),
                "reasons": r.get("reasons", [])[:6],
                "checks": r.get("checks", []),
                "scholarship_matches": r.get("scholarship_matches", [])[:3],
                "official_program_url": r["program"].get("official_program_url"),
                "last_verified": r["program"].get("last_verified"),
            }
            for r in recs
        ],
    }
    summary = f"{len(recs)} ranked recommendations produced."
    return result, summary


async def _skill_check_eligibility(payload: dict[str, Any]) -> tuple[dict, str]:
    from app.domain.eligibility import evaluate
    from app.services import catalog as catalog_svc

    program = catalog_svc.get_program(payload.get("program_id", ""))
    if program is None:
        raise ValueError("program_not_found")
    result = evaluate(payload.get("student_profile") or {}, program)
    result["program_id"] = payload["program_id"]
    result["programme"] = f"{program['name']} — {program['university_name']}"
    return result, result["summary"]


async def _skill_catalog_meta(payload: dict[str, Any]) -> tuple[dict, str]:
    from app.mcp_server.server import catalog_meta

    result = catalog_meta()
    return result, f"{result.get('programs')} programmes across {len(result.get('countries', []))} countries."


async def _skill_create_application_plan(payload: dict[str, Any]) -> tuple[dict, str]:
    from app.agents.agent2_workflow import run_agent2

    if not payload.get("application_id"):
        raise ValueError("application_id_required")
    state = await run_agent2(user_id=payload.get("user_id", ""),
                             application_id=payload["application_id"])
    readiness = state.get("readiness") or {}
    result = {
        "application_id": payload["application_id"],
        "summary": state.get("summary", {}),
        "checklist": readiness.get("items", []),
        "attention": readiness.get("attention", []),
        "tasks": state.get("tasks", []),
        "next_steps": state.get("next_steps", []),
        "trace": state.get("trace", []),
    }
    return result, (f"Plan created: {result['summary'].get('ready', 0)}/"
                    f"{result['summary'].get('required_total', 0)} documents ready, "
                    f"{len(result['tasks'])} tasks.")


async def _skill_document_gap(payload: dict[str, Any]) -> tuple[dict, str]:
    from app.mcp_server.server2 import analyse_documents

    if not payload.get("user_id"):
        raise ValueError("user_id_required")
    result = analyse_documents(payload["user_id"], payload.get("application_id"))
    return result, f"{result.get('readiness_percent', 0)}% of required documents ready."


SKILLS: dict[str, dict[str, Any]] = {
    "recommend_programs": {"agent": "researcher", "fn": _skill_recommend_programs,
                           "description": "Ranked, evidence-backed programme recommendations."},
    "check_eligibility": {"agent": "researcher", "fn": _skill_check_eligibility,
                          "description": "Eligibility of one programme for a profile."},
    "catalog_meta": {"agent": "researcher", "fn": _skill_catalog_meta,
                     "description": "Catalog metadata and verification status."},
    "create_application_plan": {"agent": "planner", "fn": _skill_create_application_plan,
                                "description": "Checklist + timeline + readiness for one application."},
    "document_gap_analysis": {"agent": "planner", "fn": _skill_document_gap,
                              "description": "Compare uploaded documents to requirements."},
}

_AGENT_SKILLS = {
    "researcher": ["recommend_programs", "check_eligibility", "catalog_meta"],
    "planner": ["create_application_plan", "document_gap_analysis"],
}


# --------------------------------------------------------------------------- dispatch
def _extract_payload(params: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Accept either structured `metadata.skill` + `metadata.payload`, or a
    plain text message beginning with the skill id."""
    metadata = params.get("metadata") or {}
    skill = metadata.get("skill")
    payload = metadata.get("payload")

    if isinstance(payload, str):
        import json
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            payload = {}
    payload = payload or {}

    if not skill:
        message = params.get("message") or {}
        text = " ".join(p.get("text", "") for p in message.get("parts", [])
                        if isinstance(p, dict) and p.get("kind") == "text").strip()
        first = text.split()[0] if text else ""
        if first in SKILLS:
            skill = first
            import json
            rest = text[len(first):].strip()
            if rest.startswith("{"):
                try:
                    payload = {**json.loads(rest), **payload}
                except json.JSONDecodeError:
                    pass
            else:
                payload.setdefault("custom_instructions", rest)
            message.setdefault("role", "user")
    return skill or "", payload


async def dispatch(skill: str, payload: dict[str, Any], *, agent: str | None = None) -> dict[str, Any]:
    """Run a skill and return a public A2A Task object."""
    _prune()
    if skill not in SKILLS:
        return _task("failed", message=f"unknown skill: {skill}",
                     metadata={"error": "unknown_skill", "available": sorted(SKILLS)})
    if agent and SKILLS[skill]["agent"] != agent:
        return _task("failed", message=f"skill {skill} does not belong to agent {agent}",
                     metadata={"error": "skill_agent_mismatch"})

    started = time.perf_counter()
    try:
        result, summary = await SKILLS[skill]["fn"](payload)
        task = _task(
            "completed",
            message=summary,
            artifacts=[{
                "artifactId": uuid.uuid4().hex,
                "name": f"{skill}-result",
                "parts": [{"kind": "text", "text": summary},
                          {"kind": "data", "data": result}],
            }],
            metadata={"skill": skill, "agent": SKILLS[skill]["agent"],
                      "duration_ms": int((time.perf_counter() - started) * 1000)},
        )
    except ValueError as exc:
        task = _task("failed", message=str(exc), metadata={"error": "invalid_request"})
    except Exception as exc:  # noqa: BLE001
        task = _task("failed", message=f"{type(exc).__name__}: {exc}",
                     metadata={"error": "internal_error"})
    return public_task(task)


def get_task(task_id: str) -> dict[str, Any] | None:
    task = _TASKS.get(task_id)
    return public_task(task) if task else None


def cancel_task(task_id: str) -> dict[str, Any] | None:
    task = _TASKS.get(task_id)
    if not task:
        return None
    if task["status"]["state"] in ("submitted", "working"):
        task["status"] = {"state": "canceled", "timestamp": _now_iso()}
    return public_task(task)


def skills_for(agent: str) -> list[str]:
    return _AGENT_SKILLS.get(agent, [])
