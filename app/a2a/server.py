"""A2A JSON-RPC 2.0 server (FastAPI).

Endpoints
---------
GET  /                                        service index
GET  /agents/{agent}/.well-known/agent-card.json   agent card (researcher | planner)
POST /agents/{agent}                          JSON-RPC 2.0: message/send, tasks/get, tasks/cancel

Run standalone:  uvicorn app.a2a.server:app --port 8001
It is also mounted inside the main API under /a2a so one process can serve both.
"""
from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.a2a import cards

AGENT_CARD_PATHS = {
    "researcher": cards.researcher_card,
    "planner": cards.planner_card,
}


def _rpc_result(request_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _rpc_error(request_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": err}


def build_a2a_router() -> FastAPI:
    a2a = FastAPI(title="StudyPath A2A", version="1.0.0",
                  description="Agent-to-Agent JSON-RPC surface for StudyPath agents.")

    @a2a.get("/")
    async def index() -> dict[str, Any]:
        return {
            "service": "StudyPath A2A",
            "protocol": "a2a/0.2",
            "agents": {
                "researcher": {
                    "card": "/agents/researcher/.well-known/agent-card.json",
                    "rpc": "/agents/researcher",
                    "skills": cards.skills_for("researcher"),
                },
                "planner": {
                    "card": "/agents/planner/.well-known/agent-card.json",
                    "rpc": "/agents/planner",
                    "skills": cards.skills_for("planner"),
                },
            },
            "methods": ["message/send", "tasks/get", "tasks/cancel"],
        }

    @a2a.get("/agents/{agent}/.well-known/agent-card.json")
    async def agent_card(agent: str, request: Request):
        builder = AGENT_CARD_PATHS.get(agent)
        if builder is None:
            return JSONResponse({"error": "unknown_agent", "agents": sorted(AGENT_CARD_PATHS)}, 404)
        base = str(request.base_url).rstrip("/")
        card = builder(base)
        card["url"] = f"{base}/agents/{agent}"
        return card

    @a2a.post("/agents/{agent}")
    async def rpc(agent: str, request: Request):
        if agent not in AGENT_CARD_PATHS:
            return JSONResponse(_rpc_error(None, -32601, f"unknown agent: {agent}"), 404)

        try:
            body: dict[str, Any] = await request.json()
        except Exception:  # noqa: BLE001
            return JSONResponse(_rpc_error(None, -32700, "parse error"), 400)

        request_id = body.get("id")
        method = body.get("method")
        params = body.get("params") or {}

        if method == "message/send":
            skill, payload = cards._extract_payload(params)
            if not skill:
                return JSONResponse(_rpc_error(
                    request_id, -32602, "missing skill",
                    {"hint": "set params.metadata.skill, or start the text part with the skill id"}))
            task = await cards.dispatch(skill, payload, agent=agent)
            return JSONResponse(_rpc_result(request_id, task))

        if method == "tasks/get":
            task_id = params.get("id") or params.get("taskId")
            task = cards.get_task(task_id) if task_id else None
            if task is None:
                return JSONResponse(_rpc_error(request_id, -32001, "task not found"))
            return JSONResponse(_rpc_result(request_id, task))

        if method == "tasks/cancel":
            task_id = params.get("id") or params.get("taskId")
            task = cards.cancel_task(task_id) if task_id else None
            if task is None:
                return JSONResponse(_rpc_error(request_id, -32001, "task not found"))
            return JSONResponse(_rpc_result(request_id, task))

        return JSONResponse(_rpc_error(request_id, -32601, f"method not found: {method}"))

    return a2a


app = build_a2a_router()
