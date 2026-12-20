"""Launch the StudyPath MCP servers over HTTP (streamable HTTP transport).

    python scripts/run_mcp_servers.py
        agent1 on :8101, agent2 on :8102, research on :8103, eligibility (agent3) on :8104

Then set:
    STUDYPATH_MCP_TRANSPORT=mcp
    STUDYPATH_MCP_SERVERS={"agent1":"http://localhost:8101/mcp","agent2":"http://localhost:8102/mcp","agent3":"http://localhost:8104/mcp"}

The LangGraph nodes will then reach the tools over the MCP protocol instead of
in-process. Verify with:  python scripts/verify_mcp.py
"""
from __future__ import annotations

import multiprocessing as mp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

AGENT1_PORT = 8101
AGENT2_PORT = 8102
RESEARCH_PORT = 8103
AGENT3_PORT = 8104

def _serve(agent: str, port: int) -> None:
    if agent == "agent1":
        from app.mcp_server.server import build_server
    elif agent == "research":
        from app.mcp_server.research_tools import build_server
    elif agent == "agent3":
        from app.mcp_server.eligibility_tools import build_server
    else:
        from app.mcp_server.server2 import build_server

    mcp = build_server()
    mcp.run(transport="http", host="0.0.0.0", port=port, path="/mcp", show_banner=False)


def main() -> None:
    procs = [
        mp.Process(target=_serve, args=("agent1", AGENT1_PORT), daemon=False),
        mp.Process(target=_serve, args=("agent2", AGENT2_PORT), daemon=False),
        mp.Process(target=_serve, args=("research", RESEARCH_PORT), daemon=False),
        mp.Process(target=_serve, args=("agent3", AGENT3_PORT), daemon=False),
    ]
    for p in procs:
        p.start()
    print(f"MCP agent1 -> http://localhost:{AGENT1_PORT}/mcp")
    print(f"MCP agent2 -> http://localhost:{AGENT2_PORT}/mcp")
    print(f"MCP research -> http://localhost:{RESEARCH_PORT}/mcp")
    print(f"MCP eligibility (agent3) -> http://localhost:{AGENT3_PORT}/mcp")
    print("Ctrl+C to stop all.")
    try:
        for p in procs:
            p.join()
    except KeyboardInterrupt:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()