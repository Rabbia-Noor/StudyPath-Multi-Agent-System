"""SOP assistant — programme-specific outlines + draft generation.

Rules taken from the blueprint:
  * The outline is aligned to the *selected programme*, not a generic template.
  * The outline/draft may only use facts the student supplied.
  * The LLM is optional, time-bounded and never invents achievements.
  * The student edits and approves the final text.
"""
from __future__ import annotations

import json
from typing import Any

from app.db.models import SopDraft
from app.services.llm import llm

_LLM_SYSTEM = (
    "You are a university admissions writing coach. You write a Statement of Purpose OUTLINE and a "
    "draft using ONLY the facts the student supplied. Never invent projects, grades, employers, "
    "awards or publications. If a fact is missing, write a bracketed placeholder like "
    "[YOUR PROJECT] instead of making one up. Address the specific programme and its named "
    "requirements. Return JSON with keys: sections (list of {section, purpose, prompts, "
    "target_words, draft}) and summary (string)."
)


def build_outline(program: dict[str, Any], facts: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministic, programme-specific SOP outline."""
    programme = program.get("name") or "the programme"
    university = program.get("university_name") or "the university"
    country = program.get("country") or "the destination country"
    field = program.get("field") or "your field"

    requirements = program.get("requirements") or []
    req_kinds = {r.get("kind") for r in requirements}
    is_research = (program.get("degree_level") or "").lower() == "doctoral" or "research_experience" in req_kinds
    has_portfolio = any("portfolio" in (r.get("label") or "").lower() for r in requirements)

    projects = facts.get("projects") or []
    achievements = facts.get("achievements") or []

    outline: list[dict[str, Any]] = [
        {
            "section": "Opening: specific motivation",
            "purpose": (f"Show why {programme} at {university} is the programme you are applying to — "
                        "not a generic " + field + " essay."),
            "prompts": [
                f"What specific problem in {field} made you want to do this master's now?",
                f"Which part of the {programme} curriculum or research groups do you want to join?",
                "What did you do that proves this interest (a project, paper, internship)?",
            ],
            "target_words": 120,
            "draft": facts.get("motivation") or "",
        },
        {
            "section": "Academic background",
            "purpose": "Connect your degree and coursework to what the programme teaches.",
            "prompts": [
                "Which 2–3 courses from your bachelor's are most relevant?",
                "What was your final-year project and what was your role?",
                f"What grade did you achieve, and how does it compare to the published requirement?",
            ],
            "target_words": 150,
            "draft": _background_draft(facts),
        },
        {
            "section": "Projects and technical evidence",
            "purpose": ("Demonstrate depth with concrete work. This is the section reviewers weigh "
                        "most heavily for offered places." if not has_portfolio else
                        "This programme explicitly evaluates a portfolio — your projects are central."),
            "prompts": [
                "What did you build, with which tools, and what was the measurable result?",
                "What was the hardest technical problem and how did you solve it?",
            ],
            "target_words": 180,
            "draft": _projects_draft(projects),
        },
        {
            "section": "Why this programme and university",
            "purpose": f"Name at least three programme-specific features of {programme} at {university}.",
            "prompts": [
                "Which modules or labs align with your goals?",
                f"How does {university}'s location in {country} support your plans?",
                "What do you expect to contribute to the cohort?",
            ],
            "target_words": 140,
            "draft": "",
        },
        {
            "section": "Achievements and recognition",
            "purpose": "Evidence of initiative beyond coursework.",
            "prompts": [
                "Any scholarship, award, competition result, publication or leadership role?",
            ],
            "target_words": 90,
            "draft": _achievements_draft(achievements),
        },
        {
            "section": ("Research plan" if is_research else "Career goals"),
            "purpose": ("State a research question you want to pursue and the method you imagine using."
                        if is_research else
                        "Show a realistic plan after graduation and how this degree is a necessary step."),
            "prompts": [
                ("Which research groups would you want to join, and why those?" if is_research
                 else "What role do you want two years after graduation?"),
                "How specifically does this curriculum get you there?",
                "Do you intend to return to your home country or work internationally?",
            ],
            "target_words": 120,
            "draft": facts.get("career_goal") or "",
        },
        {
            "section": "Closing",
            "purpose": "Short, confident close tied to the programme name.",
            "prompts": ["Summarise in two sentences why you are ready for this programme."],
            "target_words": 60,
            "draft": "",
        },
    ]
    return outline


def _background_draft(facts: dict[str, Any]) -> str:
    degree = facts.get("degree")
    major = facts.get("major")
    cgpa = facts.get("cgpa")
    if not (degree or major):
        return ""
    bits = []
    if degree and major:
        bits.append(f"I completed a {degree} in {major}")
    elif major:
        bits.append(f"My background is in {major}")
    if cgpa:
        bits.append(f"with a CGPA of {cgpa}")
    return " ".join(bits) + ". " if bits else ""


def _projects_draft(projects: list[Any]) -> str:
    if not projects:
        return ""
    lines = []
    for p in projects[:4]:
        if isinstance(p, dict):
            title = p.get("title") or "Project"
            desc = p.get("description") or ""
            lines.append(f"- {title}: {desc}".strip())
        elif isinstance(p, str) and p.strip():
            lines.append(f"- {p.strip()}")
    return "\n".join(lines)


def _achievements_draft(achievements: list[Any]) -> str:
    if not achievements:
        return ""
    return "\n".join(f"- {a}" for a in achievements[:5] if str(a).strip())


def compose_draft(program: dict[str, Any], facts: dict[str, Any],
                  outline: list[dict[str, Any]] | None = None) -> str:
    """Assemble an editable draft from the outline + student facts."""
    outline = outline or build_outline(program, facts)
    name = facts.get("full_name") or "[YOUR NAME]"
    programme = program.get("name") or "[PROGRAMME]"
    university = program.get("university_name") or "[UNIVERSITY]"

    lines: list[str] = [f"# Statement of Purpose — {programme}, {university}", ""]
    for section in outline:
        lines.append(f"## {section['section']}")
        draft = (section.get("draft") or "").strip()
        if draft:
            lines.append(draft)
        else:
            lines.append(f"[Write ~{section['target_words']} words. Use these prompts:]")
            for prompt in section.get("prompts", []):
                lines.append(f"- {prompt}")
        lines.append("")
    lines.append(f"— {name}")
    return "\n".join(lines).strip()


async def generate_draft(program: dict[str, Any], facts: dict[str, Any],
                         use_llm: bool | None = None) -> dict[str, Any]:
    """Outline + draft. Uses the LLM only when configured, with a template fallback."""
    outline = build_outline(program, facts)
    generator = "template"
    content = compose_draft(program, facts, outline)

    if llm.available and use_llm is not False:
        from app.services.llm import extract_json

        payload = {
            "programme": {k: program.get(k) for k in
                          ("name", "university_name", "country", "field", "degree_level",
                           "duration_years")},
            "requirements": [r.get("label") for r in (program.get("requirements") or [])],
            "student_facts": facts,
            "outline_sections": [s["section"] for s in outline],
        }
        text = await llm.complete(_LLM_SYSTEM, json.dumps(payload, indent=1),
                                  temperature=0.4, max_tokens=1400)
        data = extract_json(text) if text else None
        if isinstance(data, dict) and isinstance(data.get("sections"), list):
            drafted = []
            for section, base in zip(data["sections"], outline):
                if isinstance(section, dict) and section.get("draft"):
                    drafted.append({**base, "draft": str(section["draft"]).strip(),
                                    "purpose": section.get("purpose") or base["purpose"]})
                else:
                    drafted.append(base)
            if len(drafted) == len(outline):
                outline = drafted
                content = compose_draft(program, facts, outline)
                generator = "llm"
    return {"outline": outline, "content": content, "generator": generator}


def draft_to_dict(row: SopDraft) -> dict[str, Any]:
    return {
        "id": row.id, "user_id": row.user_id, "application_id": row.application_id,
        "title": row.title, "outline": row.outline or [], "content": row.content,
        "input_facts": row.input_facts or {}, "generator": row.generator,
        "approved": row.approved,
    }
