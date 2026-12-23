"""Member 2: live discovery endpoints (discover, save, verify)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.deps import current_user
from app.db.models import User
from app.services import research as research_svc
from app.services.llm_extract import discover_program_llm

router = APIRouter(prefix="/api/discovery", tags=["discovery"])


class DiscoverIn(BaseModel):
    url: str
    university_id: str | None = None
    name: str | None = None
    country: str | None = None
    extra_urls: list[str] | None = None
class WebResearchIn(BaseModel):
    country: str
    field: str
    degree: str = "Master's"
    max_pages: int = 3

class SaveIn(BaseModel):
    record: dict[str, Any]
    university_name: str | None = None
    country: str | None = None


class VerifyIn(BaseModel):
    note: str | None = None


# plain `def` on purpose: discovery uses asyncio.run internally, which must not
# run inside FastAPI's event loop. FastAPI runs sync endpoints in a thread pool.
@router.post("/discover")
def discover(payload: DiscoverIn, user: User = Depends(current_user)) -> dict[str, Any]:
    result = discover_program_llm(payload.url, name=payload.name,
                                  university_id=payload.university_id, country=payload.country,
                                  extra_urls=payload.extra_urls)
    if not result.get("ok"):
        raise HTTPException(422, result.get("error", "discovery failed"))
    return result

@router.post("/save")
def save(payload: SaveIn, user: User = Depends(current_user)) -> dict[str, Any]:
    result = research_svc.save_discovered_program(
        payload.record, payload.university_name, payload.country)
    if not result.get("ok"):
        raise HTTPException(422, result.get("error", "save failed"))
    return result


@router.post("/verify/{program_id}")
def verify(program_id: str, payload: VerifyIn, user: User = Depends(current_user)) -> dict[str, Any]:
    result = research_svc.verify_program(program_id, payload.note)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "not found"))
    return result

@router.post("/web-research")
def web_research(payload: WebResearchIn, user: User = Depends(current_user)) -> dict[str, Any]:
    from app.services.web_research import research_country
    result = research_country(payload.country, payload.field, payload.degree,
                              max_pages=min(max(payload.max_pages, 1), 3))
    if not result.get("ok"):
        raise HTTPException(422, result.get("error", "web research failed"))
    return result