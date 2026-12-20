"""Transport bridge between the LangGraph nodes and the MCP tool layer.

Two modes (STUDYPATH_MCP_TRANSPORT):

  inprocess  default. The node awaits the MCP tool coroutine directly. Zero
             IPC overhead — this is what keeps the pipeline fast.
  mcp        The node calls the tool over the real MCP protocol against a
             FastMCP HTTP server (scripts/run_mcp_servers.py). If the server is
             unreachable the bridge logs once and falls back to in-process so a
             demo never dies mid-presentation.

Both modes return the identical dict payload, so node code is transport-agnostic.
"""
from __future__ import annotations

import asyncio
import inspect
import logging
import time
from typing import Any

from app.config import settings

log = logging.getLogger("studypath.mcp")

_inproc_cache: dict[tuple[str, str], Any] = {}
_client_state: dict[str, Any] = {"checked": False, "available": {}, "warned": False}
_stats = {"inprocess": 0, "mcp": 0, "fallback": 0, "total_ms": 0}


def _registry(server_key: str) -> dict[str, Any]:
    if server_key == "agent1":
        from app.mcp_server.server import AGENT1_TOOLS
        return AGENT1_TOOLS
    if server_key == "agent2":
        from app.mcp_server.server2 import AGENT2_TOOLS
        return AGENT2_TOOLS
    if server_key == "agent3":
        from app.mcp_server.eligibility_tools import AGENT3_TOOLS
        return AGENT3_TOOLS
    raise KeyError(f"unknown MCP server key: {server_key}")


def _fn(server_key: str, tool: str):
    key = (server_key, tool)
    if key not in _inproc_cache:
        tools = _registry(server_key)
        if tool not in tools:
            raise KeyError(f"unknown MCP tool {server_key}.{tool}")
        _inproc_cache[key] = tools[tool]
    return _inproc_cache[key]


async def _ainvoke_inprocess(fn, kwargs: dict[str, Any]) -> Any:
    """Run a sync or async tool callable off the event loop when it is blocking."""
    if inspect.iscoroutinefunction(fn):
        return await fn(**kwargs)
    return await asyncio.to_thread(fn, **kwargs)


#: Persistent MCP connections, keyed by server url. Opening a session costs a full
#: MCP handshake (~2s cold); reusing it brings repeat calls into the tens of ms.
_persistent: dict[str, Any] = {}
_persistent_locks: dict[str, asyncio.Lock] = {}


def _extract_result(result: Any) -> Any:
    data = getattr(result, "data", None)
    if data is None:
        structured = getattr(result, "structured_content", None)
        if isinstance(structured, dict):
            data = structured
    if isinstance(data, dict) and "result" in data and len(data) == 1:
        data = data["result"]
    return data


async def _call_over_mcp(server_key: str, tool: str, kwargs: dict[str, Any]) -> Any:
    from fastmcp import Client

    url = settings.mcp_servers.get(server_key)
    if not url:
        raise RuntimeError(f"no MCP url configured for {server_key}")

    lock = _persistent_locks.setdefault(url, asyncio.Lock())
    async with lock:
        client = _persistent.get(url)
        if client is not None:
            try:
                return _extract_result(await client.call_tool(tool, kwargs))
            except Exception:  # noqa: BLE001 - stale session: reconnect below
                _persistent.pop(url, None)

        client = Client(url, timeout=20)
        await client.__aenter__()
        try:
            data = _extract_result(await client.call_tool(tool, kwargs))
        except Exception:
            await client.__aexit__(None, None, None)
            raise
        _persistent[url] = client
        return data


async def close_connections() -> None:
    """Release persistent MCP sessions (call on shutdown)."""
    for url, client in list(_persistent.items()):
        try:
            await client.__aexit__(None, None, None)
        except Exception:  # noqa: BLE001
            pass
        _persistent.pop(url, None)


async def call_tool(server_key: str, tool: str, **kwargs: Any) -> Any:
    """Call an MCP tool. Transport is decided by configuration; failures degrade safely."""
    started = time.perf_counter()
    try:
        if settings.mcp_transport.lower() == "mcp":
            try:
                result = await _call_over_mcp(server_key, tool, kwargs)
                _stats["mcp"] += 1
                _stats["total_ms"] += int((time.perf_counter() - started) * 1000)
                return result
            except Exception as exc:  # noqa: BLE001
                _stats["fallback"] += 1
                if not _client_state["warned"]:
                    log.warning("MCP transport failed (%s); falling back to in-process tools. %s",
                                server_key, exc)
                    _client_state["warned"] = True
        result = await _ainvoke_inprocess(_fn(server_key, tool), kwargs)
        _stats["inprocess"] += 1
        _stats["total_ms"] += int((time.perf_counter() - started) * 1000)
        return result
    except KeyError:
        raise
    except Exception as exc:  # noqa: BLE001
        log.exception("MCP tool %s.%s failed", server_key, tool)
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}


def transport_stats() -> dict[str, Any]:
    return {
        "transport": settings.mcp_transport,
        "servers": settings.mcp_servers,
        **_stats,
        "avg_ms": round(_stats["total_ms"] / max(1, _stats["inprocess"] + _stats["mcp"] + _stats["fallback"]), 2),
    }