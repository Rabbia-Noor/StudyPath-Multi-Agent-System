#!/usr/bin/env bash
# StudyPath — start the whole stack.
#
#   ./run.sh              backend + frontend (default)
#   ./run.sh --mcp        also start the two MCP servers over HTTP
#   ./run.sh --demo       seed the demo account first
#
# Ctrl+C stops everything.

set -euo pipefail
cd "$(dirname "$0")"

WITH_MCP=0
WITH_DEMO=0
for arg in "$@"; do
  case "$arg" in
    --mcp)  WITH_MCP=1 ;;
    --demo) WITH_DEMO=1 ;;
    *) echo "unknown option: $arg"; exit 1 ;;
  esac
done

if [ ! -f .env ]; then
  cp .env.example .env
  echo "created .env from .env.example"
fi

mkdir -p data data/uploads

if [ "$WITH_DEMO" = "1" ]; then
  echo "seeding demo account..."
  python3 scripts/seed_demo.py
fi

PIDS=()
cleanup() {
  echo
  echo "stopping..."
  for pid in "${PIDS[@]:-}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT INT TERM

if [ "$WITH_MCP" = "1" ]; then
  echo "starting MCP servers on :8101 and :8102..."
  python3 scripts/run_mcp_servers.py &
  PIDS+=($!)
  export STUDYPATH_MCP_TRANSPORT=mcp
  export STUDYPATH_MCP_SERVERS='{"agent1":"http://localhost:8101/mcp","agent2":"http://localhost:8102/mcp"}'
  sleep 4
fi

echo "starting backend on :8000..."
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 &
PIDS+=($!)

for i in $(seq 1 30); do
  if curl -sf http://localhost:8000/health > /dev/null 2>&1; then break; fi
  sleep 1
done
echo "  backend ready: http://localhost:8000/docs"

echo "starting frontend on :8501..."
STUDYPATH_API_URL=http://localhost:8000 \
  python3 -m streamlit run app/frontend/streamlit_app.py --server.port 8501 &
PIDS+=($!)

sleep 3
echo
echo "StudyPath is running"
echo "  app       http://localhost:8501"
echo "  api docs  http://localhost:8000/docs"
echo "  a2a index http://localhost:8000/a2a/"
echo "  demo user demo@studypath.app / demo1234  (run ./run.sh --demo once)"
echo
wait
