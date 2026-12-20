"""StudyPath FastAPI application.

Run:  uvicorn app.main:app --reload --port 8000

Mounts
------
/api/*      REST API (auth, profile, research, recommendations, applications, documents, SOP)
/a2a        A2A JSON-RPC surface (agent cards + message/send)
/health     liveness + subsystem status
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.a2a.server import build_a2a_router
from app.api.routers import applications, auth, research
from app.api.routers import discovery as discovery_router
from app.config import settings
from app.db.base import init_db
from app.services.catalog import ensure_seeded
from app.services.llm import llm
from app.mcp_server.client import transport_stats

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("studypath")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    created = ensure_seeded()
    log.info("Database ready. Catalog seeded: %s", created or "already present")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="StudyPath API",
        version="1.0.0",
        description=(
            "Agentic study-abroad platform: LangGraph agents, MCP tools, A2A surface, "
            "deterministic eligibility + ranking."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"], allow_credentials=True,
        allow_methods=["*"], allow_headers=["*"],
    )

    app.include_router(auth.router)
    app.include_router(auth.profile_router)
    app.include_router(research.router)
    app.include_router(applications.router)
    app.include_router(discovery_router.router)
    # A2A surface, served from the same process
    a2a_app = build_a2a_router()
    app.mount("/a2a", a2a_app)

    @app.get("/health", tags=["system"])
    def health() -> dict[str, Any]:
        from app.mcp_server.server import catalog_meta
        meta = catalog_meta()
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": "1.0.0",
            "catalog": {
                "programs": meta.get("programs"),
                "universities": meta.get("universities"),
                "countries": len(meta.get("countries", [])),
                "last_verified": meta.get("last_verified"),
            },
            "llm": {"enabled": llm.available, "model": llm.name, "stats": llm.stats()},
            "mcp": transport_stats(),
            "a2a": {"mounted_at": "/a2a", "card": "/a2a/agents/researcher/.well-known/agent-card.json"},
        }

    @app.get("/", tags=["system"])
    def root() -> dict[str, Any]:
        return {
            "service": "StudyPath",
            "docs": "/docs",
            "health": "/health",
            "a2a_index": "/a2a/",
            "api_prefix": "/api",
        }

    return app


app = create_app()
