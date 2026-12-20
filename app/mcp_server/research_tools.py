"""Member 2 MCP tools: University Research & Discovery."""
from __future__ import annotations
from app.services import llm_extract as llm_extract_svc
from typing import Any

from app.services import catalog as catalog_svc
from app.services import discovery as discovery_svc
from app.services import research as research_svc


def _ok(**kw: Any) -> dict[str, Any]:
    return {"ok": True, **kw}


def _err(message: str, **kw: Any) -> dict[str, Any]:
    return {"ok": False, "error": message, **kw}


def search_universities(countries: list[str] | None = None, degree_level: str | None = None,
                        field: str | None = None, limit: int = 20) -> dict[str, Any]:
    """Search universities/programmes by country, degree level and field."""
    programs = catalog_svc.search_programs(
        countries=countries or None, degree_level=degree_level, field=field, limit=limit)
    items = [{
        "program_id": p["id"], "program": p["name"], "university": p["university_name"],
        "country": p["country"], "degree_level": p["degree_level"], "field": p["field"],
        "annual_tuition": p["annual_tuition"], "currency": p["currency"],
        "official_program_url": p["official_program_url"],
        "last_verified": p["last_verified"], "data_quality": p["data_quality"],
    } for p in programs]
    return _ok(results=items, count=len(items))


def get_university_details(university_id: str) -> dict[str, Any]:
    """University info plus its programmes."""
    uni = next((u for u in catalog_svc.list_universities() if u["id"] == university_id), None)
    if uni is None:
        return _err("university_not_found", university_id=university_id)
    progs = [{"program_id": p["id"], "name": p["name"], "degree_level": p["degree_level"],
              "field": p["field"]}
             for p in catalog_svc.list_programs() if p["university_id"] == university_id]
    return _ok(university=uni, programs=progs)


def get_admission_requirements(program_id: str) -> dict[str, Any]:
    """Admission requirements with source link and verification date."""
    p = catalog_svc.get_program(program_id)
    if p is None:
        return _err("program_not_found", program_id=program_id)
    return _ok(program_id=program_id, program=p["name"], requirements=p["requirements"],
               language_of_instruction=p["language_of_instruction"],
               source_url=p["official_requirements_url"] or p["official_program_url"],
               last_verified=p["last_verified"], data_quality=p["data_quality"])


def get_fees_and_scholarships(program_id: str) -> dict[str, Any]:
    """Tuition, application fee and scholarships with sources."""
    p = catalog_svc.get_program(program_id)
    if p is None:
        return _err("program_not_found", program_id=program_id)
    return _ok(program_id=program_id, program=p["name"], annual_tuition=p["annual_tuition"],
               currency=p["currency"], application_fee=p["application_fee"],
               scholarships=p["scholarships"], sources=p["sources"],
               last_verified=p["last_verified"], data_quality=p["data_quality"])


def get_deadlines(program_id: str) -> dict[str, Any]:
    """Application deadline, intakes and scholarship deadlines."""
    p = catalog_svc.get_program(program_id)
    if p is None:
        return _err("program_not_found", program_id=program_id)
    return _ok(program_id=program_id, program=p["name"],
               application_deadline=p["application_deadline"], intakes=p["intakes"],
               scholarship_deadlines=[{"name": s["name"], "deadline": s["deadline"]}
                                      for s in p["scholarships"]],
               source_url=p["official_program_url"], last_verified=p["last_verified"],
               data_quality=p["data_quality"])


def discover_program_from_url(url: str, name: str | None = None, university_id: str | None = None,
                              country: str | None = None) -> dict[str, Any]:
    """Fetch an official programme page and extract a draft record (not saved)."""
    return llm_extract_svc.discover_program_llm(url, name=name, university_id=university_id,
                                                country=country)


def save_discovered_program(record: dict[str, Any], university_name: str | None = None,
                            country: str | None = None) -> dict[str, Any]:
    """Save a discovered record as needs_verification with its source link."""
    return research_svc.save_discovered_program(record, university_name, country)


RESEARCH_TOOLS = {
    "search_universities": search_universities,
    "get_university_details": get_university_details,
    "get_admission_requirements": get_admission_requirements,
    "get_fees_and_scholarships": get_fees_and_scholarships,
    "get_deadlines": get_deadlines,
    "discover_program_from_url": discover_program_from_url,
    "save_discovered_program": save_discovered_program,
}


def build_server():
    from fastmcp import FastMCP

    mcp = FastMCP(
        "studypath-research",
        instructions="University research and discovery tools. Every result carries source URLs "
                     "and verification dates.",
    )
    for name, fn in RESEARCH_TOOLS.items():
        mcp.tool(fn, name=name, description=(fn.__doc__ or "").strip())
    return mcp