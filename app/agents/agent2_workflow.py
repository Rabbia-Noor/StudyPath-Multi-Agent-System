"""Agent 2 — Application Planning (LangGraph).

Runs ONLY when the student explicitly asks for an application plan for ONE
selected programme. Never auto-fires for every recommendation from Agent 1.

Graph
-----
    START → load_context → build_checklist → save_checklist
          → analyse_documents → sync_status → plan_timeline
          → next_steps → finalize → END

Every step goes through an MCP tool (agent2.*) and is deterministic. The LLM is
not used here: checklists, gaps and dates must be reproducible and auditable.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.mcp_server.client import call_tool
from app.schemas import ApplicationPlanState


def _stamp(state: ApplicationPlanState, node: str, started: float, detail: dict | None = None) -> None:
    ms = int((time.perf_counter() - started) * 1000)
    state.setdefault("trace", []).append({
        "node": node, "ms": ms, "at": datetime.now(timezone.utc).isoformat(), **(detail or {}),
    })


async def load_context(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    result = await call_tool("agent2", "load_application_context",
                             user_id=state["user_id"], application_id=state["application_id"])
    if not isinstance(result, dict) or not result.get("ok"):
        state["trace"] = state.get("trace", []) + [
            {"node": "load_context", "ms": 0, "error": "application_not_found"}]
        state["program"] = {}
        return state
    state["program"] = result["program"]
    state["documents"] = result.get("documents", [])
    state["application"] = result.get("application", {})  # type: ignore[typeddict-item]
    _stamp(state, "load_context", started, {"program": result["program"]["id"] if result.get("program") else None})
    return state


async def build_checklist(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    program = state.get("program") or {}
    if not program:
        state["checklist"] = []
        _stamp(state, "build_checklist", started, {"items": 0})
        return state
    result = await call_tool("agent2", "build_checklist", program=program)
    items = result.get("checklist", []) if isinstance(result, dict) else []
    state["checklist"] = items
    _stamp(state, "build_checklist", started, {"items": len(items)})
    return state


async def save_checklist(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    items = state.get("checklist") or []
    if items:
        await call_tool("agent2", "save_checklist",
                        application_id=state["application_id"], checklist=items)
    _stamp(state, "save_checklist", started, {"saved": len(items)})
    return state


async def analyse_documents(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    result = await call_tool("agent2", "analyse_documents",
                             user_id=state["user_id"], application_id=state["application_id"])
    state["readiness"] = result if isinstance(result, dict) else {}
    _stamp(state, "analyse_documents", started,
           {"readiness": (state["readiness"] or {}).get("readiness_percent")})
    return state


async def sync_status(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    await call_tool("agent2", "sync_checklist_status",
                    user_id=state["user_id"], application_id=state["application_id"])
    _stamp(state, "sync_status", started)
    return state


async def plan_timeline(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    app = state.get("application") or {}  # type: ignore[typeddict-item]
    program = state.get("program") or {}
    deadline = app.get("deadline") or program.get("application_deadline")

    gaps = [
        item["label"] for item in (state.get("readiness") or {}).get("attention", [])
    ]
    result = await call_tool("agent2", "generate_timeline",
                             application_id=state["application_id"], deadline=deadline,
                             doc_gaps=gaps)
    state["tasks"] = result.get("tasks", []) if isinstance(result, dict) else []
    _stamp(state, "plan_timeline", started,
           {"tasks": len(state["tasks"]), "deadline": deadline})
    return state


async def next_steps(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    result = await call_tool("agent2", "next_steps",
                             user_id=state["user_id"], application_id=state["application_id"])
    state["next_steps"] = result.get("steps", []) if isinstance(result, dict) else []
    _stamp(state, "next_steps", started, {"steps": len(state["next_steps"])})
    return state


async def finalize(state: ApplicationPlanState) -> ApplicationPlanState:
    started = time.perf_counter()
    readiness = state.get("readiness") or {}
    state["summary"] = {  # type: ignore[typeddict-item]
        "readiness_percent": readiness.get("readiness_percent", 0),
        "required_total": readiness.get("required_total", 0),
        "ready": readiness.get("ready", 0),
        "tasks_total": len(state.get("tasks") or []),
        "checklist_total": len(state.get("checklist") or []),
    }
    _stamp(state, "finalize", started)
    return state


def build_graph():
    g = StateGraph(ApplicationPlanState)
    for name, fn in [
        ("load_context", load_context), ("build_checklist", build_checklist),
        ("save_checklist", save_checklist), ("analyse_documents", analyse_documents),
        ("sync_status", sync_status), ("plan_timeline", plan_timeline),
        ("next_steps", next_steps), ("finalize", finalize),
    ]:
        g.add_node(name, fn)
    g.add_edge(START, "load_context")
    g.add_edge("load_context", "build_checklist")
    g.add_edge("build_checklist", "save_checklist")
    g.add_edge("save_checklist", "analyse_documents")
    g.add_edge("analyse_documents", "sync_status")
    g.add_edge("sync_status", "plan_timeline")
    g.add_edge("plan_timeline", "next_steps")
    g.add_edge("next_steps", "finalize")
    g.add_edge("finalize", END)
    return g.compile()


_GRAPH = None


def get_graph():
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    return _GRAPH


async def run_agent2(*, user_id: str, application_id: str) -> ApplicationPlanState:
    graph = get_graph()
    initial: ApplicationPlanState = {
        "user_id": user_id, "application_id": application_id, "trace": [],
    }
    return await graph.ainvoke(initial)
