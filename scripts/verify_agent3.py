"""Quick check that the Member 3 (eligibility) MCP tools work end to end.

    python scripts/verify_agent3.py
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.mcp_server.client import call_tool  # noqa: E402

PROFILE = {
    "degree": "Bachelors", "major": "Computer Science",
    "cgpa": 3.3, "cgpa_scale": 4.0, "ielts": 6.5,
}
PREFS = {"desired_degree": "Masters", "preferred_countries": [],
         "tuition_budget_annual": 10000, "currency": "EUR"}


async def main() -> None:
    r = await call_tool("agent3", "check_eligibility", profile=PROFILE, program_id="sapienza-ms-cs")
    print("check_eligibility :", r.get("ok"), r.get("eligibility"), "-", r.get("summary"))

    r = await call_tool("agent3", "recommend_programs", profile=PROFILE, preferences=PREFS, limit=5)
    print("recommend_programs:", r.get("ok"), "count =", r.get("count"), "counts =", r.get("counts"))
    top = r.get("recommendations", [])
    for item in top[:3]:
        print("   ", item["rank"], item.get("university_name"), "|", item["eligibility"], "|", item["score"])

    ids = [x["program_id"] for x in top[:2]]
    if len(ids) == 2:
        r = await call_tool("agent3", "compare_programs", profile=PROFILE, preferences=PREFS, program_ids=ids)
        print("compare_programs  :", r.get("ok"), "programs =", r.get("count"), "summary =", r.get("summary"))

    r = await call_tool("agent3", "list_saved_programs", user_id="no-such-user")
    print("list_saved        :", r.get("ok"), "count =", r.get("count"))


if __name__ == "__main__":
    asyncio.run(main())