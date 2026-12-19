"""Optional LLM client with hard latency bounds.

Design goals (speed + reliability):
* NEVER on the critical path — every caller has a deterministic fallback.
* Hard per-call timeout, bounded concurrency, one retry.
* In-process TTL cache keyed by (model, prompt hash) so repeated UI renders and
  re-runs cost nothing.
* Works with any OpenAI-compatible /chat/completions endpoint.
* If no API key is configured, `available` is False and callers silently fall
  back to template generation. The whole product still works.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from typing import Any

import httpx

from app.config import settings

log = logging.getLogger("studypath.llm")

_cache: dict[str, tuple[float, str]] = {}
_CACHE_MAX = 512
_semaphore: asyncio.Semaphore | None = None
_stats = {"calls": 0, "hits": 0, "timeouts": 0, "errors": 0, "total_ms": 0}


def _get_semaphore() -> asyncio.Semaphore:
    global _semaphore
    if _semaphore is None:
        _semaphore = asyncio.Semaphore(4)
    return _semaphore


def cache_key(model: str, system: str, user: str, temperature: float) -> str:
    raw = f"{model}|{temperature}|{system}|{user}".encode()
    return hashlib.sha256(raw).hexdigest()


def _cache_get(key: str) -> str | None:
    entry = _cache.get(key)
    if not entry:
        return None
    ts, value = entry
    if time.time() - ts > settings.llm_cache_ttl_seconds:
        _cache.pop(key, None)
        return None
    return value


def _cache_put(key: str, value: str) -> None:
    if len(_cache) >= _CACHE_MAX:
        # drop the oldest third
        for k in sorted(_cache, key=lambda k: _cache[k][0])[: _CACHE_MAX // 3]:
            _cache.pop(k, None)
    _cache[key] = (time.time(), value)


class LLMClient:
    def __init__(self) -> None:
        self.base_url = settings.llm_base_url.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model = settings.llm_model
        self.timeout = settings.llm_timeout_seconds

    @property
    def available(self) -> bool:
        return settings.llm_enabled

    @property
    def name(self) -> str:
        return self.model if self.available else "template"

    async def complete(self, system: str, user: str, *, temperature: float = 0.2,
                       max_tokens: int = 500) -> str | None:
        """Return text, or None if unavailable / slow / failing. Never raises."""
        if not self.available:
            return None

        key = cache_key(self.model, system, user, temperature)
        cached = _cache_get(key)
        if cached is not None:
            _stats["hits"] += 1
            return cached

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

        started = time.perf_counter()
        async with _get_semaphore():
            for attempt in range(2):
                try:
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        resp = await client.post(
                            f"{self.base_url}/chat/completions", json=payload, headers=headers
                        )
                        resp.raise_for_status()
                        data = resp.json()
                    text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
                    if text:
                        _cache_put(key, text)
                        _stats["calls"] += 1
                        _stats["total_ms"] += int((time.perf_counter() - started) * 1000)
                        return text
                    return None
                except (httpx.TimeoutException, asyncio.TimeoutError):
                    _stats["timeouts"] += 1
                    if attempt == 0:
                        continue
                    return None
                except Exception as exc:  # noqa: BLE001 - LLM must never break the pipeline
                    _stats["errors"] += 1
                    log.warning("LLM call failed: %s", exc)
                    return None
        return None

    async def complete_json(self, system: str, user: str, *, temperature: float = 0.1,
                            max_tokens: int = 600) -> Any | None:
        text = await self.complete(system, user, temperature=temperature, max_tokens=max_tokens)
        if not text:
            return None
        return extract_json(text)

    def stats(self) -> dict[str, Any]:
        avg = (_stats["total_ms"] / _stats["calls"]) if _stats["calls"] else 0
        return {**_stats, "avg_ms": round(avg, 1), "cached_entries": len(_cache),
                "available": self.available, "model": self.name}


def extract_json(text: str) -> Any | None:
    """Tolerant JSON extraction from an LLM response."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("```", 2)[1] if text.count("```") >= 2 else text.strip("`")
        if text.lstrip().lower().startswith("json"):
            text = text.lstrip()[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = min([i for i in (text.find("{"), text.find("[")) if i != -1], default=-1)
    if start == -1:
        return None
    for end in range(len(text), start, -1):
        chunk = text[start:end]
        try:
            return json.loads(chunk + ("}" if chunk.count("{") > chunk.count("}") else ""))
        except json.JSONDecodeError:
            continue
    return None


llm = LLMClient()
