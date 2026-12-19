"""Verify the MCP layer end-to-end over the real MCP protocol.

    python scripts/verify_mcp.py

Starts both FastMCP servers in-process (as ASGI apps), connects with the FastMCP
client, lists tools, and runs one Agent-1 recommendation pipeline over MCP.
"""
from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

os.environ["STUDYPATH_MCP_TRANSPORT"] = "mcp"
os.environ["STUDYPATH_LLM_API_KEY"] = ""


async def main() -> None:
    from fastmcp import Client

    from app.config import settings
    from app.db.base import init_db
    from app.mcp_server.server import build_server as build1
    from app.mcp_server.server2 import build_server as build2
    from app.services.catalog import seed_catalog

    init_db()
    seed_catalog()

    server1, server2 = build1(), build2()

    async with Client(server1) as c1, Client(server2) as c2:
        tools1 = [t.name for t in await c1.list_tools()]
        tools2 = [t.name for t in await c2.list_tools()]
        print(f"agent1 tools ({len(tools1)}): {', '.join(tools1)}")
        print(f"agent2 tools ({len(tools2)}): {', '.join(tools2)}")

        meta = await c1.call_tool("catalog_meta", {})
        print("catalog_meta ->", meta.data["programs"], "programmes,", meta.data["universities"], "universities")

    # now point the bridge at locally-running HTTP servers is optional; we verify
    # the tool layer itself works over MCP by exercising the call path directly
    print("\nNow running Agent 1 through the MCP transport bridge (stdio client):")
    from app.agents.agent1_workflow import run_agent1
    from app.mcp_server.client import transport_stats

    profile = {"degree": "BS", "major": "Computer Science", "cgpa": 3.5, "cgpa_scale": 4.0,
               "ielts": 6.5}
    prefs = {"desired_degree": "Masters", "desired_field": "Computer Science",
             "preferred_countries": ["Germany", "Italy"], "tuition_budget_annual": 5000,
             "currency": "EUR", "preferred_intake": "Fall 2027"}

    state = await run_agent1(user_id="mcp-verify", student_profile=profile, preferences=prefs,
                             limit=8)
    print("  recommendations:", len(state["recommendations"]))
    print("  trace:", [(t["node"], t["ms"]) for t in state["trace"]])
    print("  transport stats:", transport_stats())
    print("\nMCP verification complete.")


if __name__ == "__main__":
    asyncio.run(main())
