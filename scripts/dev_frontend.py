#!/usr/bin/env python3
"""Run the Streamlit frontend and restart it whenever a frontend file changes.

Why this exists
---------------
Streamlit re-executes the *entry script* (`app/frontend/streamlit_app.py`) on
every rerun, but modules it imports (`views/*.py`, `components/*.py`,
`theme.py`, `api_client.py`) stay in `sys.modules` for the life of the process.
With `--server.runOnSave` a change to the entry script reloads it, yet changes
to any imported view module are NOT picked up: the browser keeps rendering the
old page until the process is restarted. That is the "I edited a file and
nothing changed" trap.

This supervisor watches every file under `app/frontend/` and `.streamlit/`,
and restarts the Streamlit child process on any change, so saving a file is
enough. It replaces the manual stop/start dance while developing.

Usage
-----
    python3 scripts/dev_frontend.py            # port 8501, API on :8000
    python3 scripts/dev_frontend.py --port 8501 --api-url http://localhost:8000

The Streamlit output is passed straight through, so the usual startup banner
still appears in the log. Ctrl-C (or SIGTERM) stops both processes.
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "app" / "frontend"
CONFIG = ROOT / ".streamlit" / "config.toml"
POLL_SECONDS = 1.0
SETTLE_SECONDS = 0.6          # let a multi-file save finish before restarting


def snapshot() -> dict[str, tuple[float, int]]:
    """mtime + size of every relevant file, so any edit changes the map."""
    files = list(FRONTEND.rglob("*.py")) + ([CONFIG] if CONFIG.exists() else [])
    out: dict[str, tuple[float, int]] = {}
    for path in files:
        try:
            stat = path.stat()
        except OSError:
            continue
        out[str(path)] = (stat.st_mtime, stat.st_size)
    return out


def start_server(port: int, api_url: str | None) -> subprocess.Popen:
    env = os.environ.copy()
    if api_url:
        env["STUDYPATH_API_URL"] = api_url
    cmd = [
        sys.executable, "-m", "streamlit", "run", str(FRONTEND / "streamlit_app.py"),
        "--server.port", str(port),
        "--server.address", "0.0.0.0",
        "--server.headless", "true",
    ]
    return subprocess.Popen(cmd, cwd=str(ROOT), env=env)


def stop_server(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=8)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=5)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8501)
    parser.add_argument("--api-url", default=os.environ.get("STUDYPATH_API_URL", "http://localhost:8000"))
    args = parser.parse_args()

    child = start_server(args.port, args.api_url)
    state = snapshot()
    stopping = False

    def handle_signal(signum, _frame):  # noqa: ANN001 - signal handler signature
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    print(f"[dev] frontend watching {FRONTEND} — restarting on save", flush=True)
    try:
        while not stopping:
            time.sleep(POLL_SECONDS)
            if child.poll() is not None and not stopping:
                # Streamlit died on its own (syntax error at import time, etc.):
                # bring it back so the next save can succeed.
                print(f"[dev] streamlit exited (code {child.returncode}); restarting", flush=True)
                child = start_server(args.port, args.api_url)
                state = snapshot()
                continue

            current = snapshot()
            if current != state:
                changed = [Path(p).name for p in current if state.get(p) != current[p]]
                time.sleep(SETTLE_SECONDS)
                current = snapshot()
                print(f"[dev] change detected: {', '.join(changed[:4])}"
                      f"{'…' if len(changed) > 4 else ''} — restarting frontend", flush=True)
                stop_server(child)
                child = start_server(args.port, args.api_url)
                state = current
    finally:
        stop_server(child)
        print("[dev] frontend stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
