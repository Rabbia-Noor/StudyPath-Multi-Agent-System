"""MCP tools — Agent 2 (Application Planning & Document Management).

All tools are plain callables callable in-process AND via FastMCP.
They are deterministic and never require the LLM.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.db.base import session_scope
from app.db.models import (
    Application,
    ApplicationTask,
    Document,
    DocumentRequirement,
)
from app.services import catalog as catalog_svc


def _ok(**kw: Any) -> dict[str, Any]:
    return {"ok": True, **kw}


# --------------------------------------------------------------------------- document checklist rules
#: Maps program requirement kinds -> documents the student must provide.
DOC_RULES: list[tuple[str, str, str]] = [
    ("required_degree", "transcript", "Academic transcripts"),
    ("required_degree", "degree_certificate", "Degree / graduation certificate"),
    ("min_cgpa", "transcript", "Academic transcripts"),
    ("ielts", "ielts", "IELTS score report"),
    ("toefl", "toefl", "TOEFL score report"),
    ("gre", "gre", "GRE score report"),
    ("gmat", "gmat", "GMAT score report"),
    ("required_field", "transcript", "Academic transcripts"),
]

#: Documents that every application needs regardless of published requirements.
BASE_DOCS: list[tuple[str, str, bool]] = [
    ("cv", "Curriculum Vitae (CV)", True),
    ("sop", "Statement of Purpose", True),
    ("passport", "Passport / national ID copy", True),
    ("recommendation_letter", "Recommendation letter", True),
]

DOC_LABELS = {
    "transcript": "Academic transcripts",
    "degree_certificate": "Degree / graduation certificate",
    "ielts": "IELTS score report",
    "toefl": "TOEFL score report",
    "gre": "GRE score report",
    "gmat": "GMAT score report",
    "cv": "Curriculum Vitae (CV)",
    "sop": "Statement of Purpose",
    "recommendation_letter": "Recommendation letter",
    "passport": "Passport / national ID copy",
    "application_form": "Completed application form",
    "portfolio": "Portfolio of projects",
    "other": "Other supporting document",
}


def build_checklist(program: dict[str, Any]) -> dict[str, Any]:
    """Derive the required-document checklist from a specific programme's requirements.

    The checklist is PROGRAMME-SPECIFIC: a programme that requires GRE gets a GRE
    row, one that does not, does not.
    """
    required: dict[str, dict[str, Any]] = {}
    for req in program.get("requirements") or []:
        kind = (req.get("kind") or "").lower()
        priority = req.get("priority", "mandatory")
        for rule_kind, doc_type, label in DOC_RULES:
            if kind == rule_kind:
                entry = required.setdefault(doc_type, {
                    "doc_type": doc_type, "label": label, "required": False, "note": None,
                })
                if priority == "mandatory":
                    entry["required"] = True
                entry["note"] = f"Required because programme lists: {req.get('label')}"

    # A programme with any 'other' requirement (portfolio, interview, document check)
    # should surface it so it does not get missed.
    for req in program.get("requirements") or []:
        kind = (req.get("kind") or "").lower()
        if kind in ("portfolio", "interview") or "portfolio" in (req.get("label") or "").lower():
            if kind == "interview":
                continue
            required.setdefault("portfolio", {
                "doc_type": "portfolio", "label": DOC_LABELS["portfolio"],
                "required": False,
                "note": f"Programme lists: {req.get('label')}",
            })

    for doc_type, label, is_required in BASE_DOCS:
        required.setdefault(doc_type, {
            "doc_type": doc_type, "label": label, "required": is_required, "note": None,
        })

    items = sorted(required.values(), key=lambda x: (not x["required"], x["doc_type"]))
    return _ok(checklist=items, count=len(items),
               required_count=sum(1 for i in items if i["required"]))


def save_checklist(application_id: str, checklist: list[dict[str, Any]]) -> dict[str, Any]:
    """Persist the checklist rows for one application, reconciling with existing."""
    with session_scope() as db:
        existing = {
            row.doc_type: row
            for row in db.execute(
                select(DocumentRequirement).where(DocumentRequirement.application_id == application_id)
            ).scalars().all()
        }
        created = 0
        for item in checklist:
            row = existing.pop(item["doc_type"], None)
            if row is None:
                db.add(DocumentRequirement(
                    application_id=application_id, doc_type=item["doc_type"],
                    label=item["label"], required=item.get("required", True),
                    status=item.get("status", "missing"), note=item.get("note"),
                ))
                created += 1
            else:
                row.label = item["label"]
                row.required = item.get("required", row.required)
                if item.get("note"):
                    row.note = item["note"]
        # rows that no longer apply to this programme -> drop them
        for row in existing.values():
            db.delete(row)
    return _ok(created=created, total=len(checklist))


def analyse_documents(user_id: str, application_id: str | None = None) -> dict[str, Any]:
    """Compare the student's uploaded document TYPES against the checklist.

    Checks presence + readability only. Never claims to verify authenticity.
    """
    with session_scope() as db:
        docs = db.execute(
            select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc())
        ).scalars().all()

        by_type: dict[str, dict[str, Any]] = {}
        for d in docs:
            dtype = d.detected_type or d.declared_type or "other"
            by_type.setdefault(dtype, {
                "id": d.id, "filename": d.filename, "doc_type": dtype,
                "readability": d.readability, "text_extractable": d.text_extractable,
                "detected": bool(d.detected_type), "facts": d.extracted_facts or {},
            })

        checklist = []
        if application_id:
            checklist = [
                {"id": r.id, "doc_type": r.doc_type, "label": r.label, "required": r.required,
                 "status": r.status, "note": r.note, "document_id": r.document_id}
                for r in db.execute(
                    select(DocumentRequirement).where(DocumentRequirement.application_id == application_id)
                ).scalars().all()
            ]

        items: list[dict[str, Any]] = []
        for row in checklist:
            doc = by_type.get(row["doc_type"])
            status = row["status"]
            if doc and status in ("missing", "needs_review"):
                status = "uploaded" if doc["readability"] in ("ok", "unknown") else "needs_review"
            items.append({
                **row,
                "status": status,
                "matched_document": doc,
                "readable": bool(doc and doc["readability"] == "ok"),
            })

        required = [i for i in items if i["required"]]
        satisfied = [i for i in required
                     if i["status"] in ("uploaded", "not_applicable", "will_provide_later")]
        readiness = int(round(100 * len(satisfied) / len(required))) if required else 0

        attention = [
            {"doc_type": i["doc_type"], "label": i["label"], "status": i["status"],
             "reason": (
                 "Missing" if i["status"] == "missing"
                 else "Uploaded file is hard to read" if i["status"] == "needs_review"
                 else i.get("note") or "Needs attention"
             )}
            for i in required if i["status"] not in ("uploaded", "not_applicable", "will_provide_later")
        ]

        return _ok(
            readiness_percent=readiness,
            ready=len(satisfied),
            required_total=len(required),
            items=items,
            attention=attention,
            uploaded_types=sorted(by_type.keys()),
            document_count=len(docs),
            disclaimer=("StudyPath checks file presence, readability and extracted content only. "
                        "It does not verify the authenticity of certificates."),
        )


def sync_checklist_status(user_id: str, application_id: str) -> dict[str, Any]:
    """Write uploaded-document matches back onto the checklist rows."""
    with session_scope() as db:
        docs = db.execute(select(Document).where(Document.user_id == user_id)).scalars().all()
        by_type: dict[str, Document] = {}
        for d in docs:
            dtype = d.detected_type or d.declared_type
            if dtype:
                by_type.setdefault(dtype, d)

        updated = 0
        for row in db.execute(
            select(DocumentRequirement).where(DocumentRequirement.application_id == application_id)
        ).scalars().all():
            if row.status in ("not_applicable", "will_provide_later"):
                continue
            doc = by_type.get(row.doc_type)
            if doc:
                new_status = "uploaded" if doc.readability in ("ok", "unknown") else "needs_review"
                if row.status != new_status or row.document_id != doc.id:
                    row.status = new_status
                    row.document_id = doc.id
                    updated += 1
            elif row.status == "uploaded":
                # the student deleted the file
                row.status = "missing"
                row.document_id = None
                updated += 1
    return _ok(updated=updated)


def generate_timeline(application_id: str, deadline: str | None,
                      doc_gaps: list[str] | None = None) -> dict[str, Any]:
    """Create a backwards-planned task list from the application deadline."""
    from datetime import date, datetime, timedelta

    doc_gaps = doc_gaps or []
    today = date.today()
    deadline_date = None
    if deadline:
        try:
            deadline_date = datetime.strptime(deadline[:10], "%Y-%m-%d").date()
        except ValueError:
            deadline_date = None

    # (title, description, category, offset_days_before_deadline)
    template: list[tuple[str, str, str, int]] = [
        ("Confirm programme eligibility",
         "Re-check your degree, CGPA and English score against the official page.", "general", 90),
        ("Prepare academic documents",
         "Order official transcripts and degree certificate; confirm sealed/attested format.", "documents", 75),
        ("Book or retake the English test",
         "Reserve a test date that allows time for the score report to arrive before the deadline.",
         "test", 70),
        ("Draft your Statement of Purpose",
         "Use the StudyPath SOP outline for this programme and revise at least twice.", "essay", 45),
        ("Finalise your CV",
         "One page, programme-relevant projects first, quantified outcomes.", "essay", 40),
        ("Request recommendation letters",
         "Ask referees early and send them your CV and SOP draft.", "documents", 35),
        ("Complete the online application form",
         "Create the portal account, enter personal details and upload documents.", "submission", 20),
        ("Pay the application fee and submit",
         "Check the fee, pay, submit, and save the submission confirmation.", "submission", 7),
        ("Track the admission decision",
         "Monitor the portal and respond to any requests for extra documents.", "followup", 2),
    ]

    with session_scope() as db:
        existing = db.execute(
            select(ApplicationTask).where(ApplicationTask.application_id == application_id)
        ).scalars().all()
        already = {t.title for t in existing}

        created = 0
        order = len(existing)
        for title, desc, category, offset in template:
            if title in already:
                continue
            due = None
            if deadline_date:
                due = (deadline_date - timedelta(days=offset)).isoformat()
            elif offset == 90:
                due = today.isoformat()
            db.add(ApplicationTask(
                application_id=application_id, title=title, description=desc,
                category=category, due_date=due, offset_days_before_deadline=offset,
                status="todo", order_index=order,
            ))
            order += 1
            created += 1

        # extra, gap-specific task for each missing required document
        for gap in doc_gaps[:6]:
            title = f"Provide: {gap}"
            if title in already:
                continue
            due = (deadline_date - timedelta(days=55)).isoformat() if deadline_date else None
            db.add(ApplicationTask(
                application_id=application_id, title=title,
                description="Upload this document in StudyPath so the readiness report updates.",
                category="documents", due_date=due,
                offset_days_before_deadline=55, status="todo", order_index=order,
            ))
            order += 1
            created += 1

        db.flush()   # sessions run with autoflush=False — flush pending tasks before reading
        rows = db.execute(
            select(ApplicationTask).where(ApplicationTask.application_id == application_id)
            .order_by(ApplicationTask.order_index, ApplicationTask.due_date)
        ).scalars().all()
        tasks = [{"id": t.id, "title": t.title, "description": t.description,
                  "category": t.category, "due_date": t.due_date, "status": t.status,
                  "order_index": t.order_index,
                  "offset_days_before_deadline": t.offset_days_before_deadline} for t in rows]

    deadline_known = deadline_date is not None
    return _ok(
        tasks=tasks, created=created, deadline_known=deadline_known,
        note=("Dates are calculated backwards from the official deadline. Verify the deadline on "
              "the programme page — it is stored as published at %s." % deadline) if deadline_known
        else "No machine-readable deadline is published for this programme; dates must be set manually.",
    )


def load_application_context(user_id: str, application_id: str) -> dict[str, Any]:
    """One call that gathers everything Agent 2 needs for planning."""
    with session_scope() as db:
        app_row = db.get(Application, application_id)
        if app_row is None or app_row.user_id != user_id:
            return {"ok": False, "error": "application_not_found"}
        program = catalog_svc.get_program(app_row.program_id, db)
        return _ok(
            application={
                "id": app_row.id, "user_id": app_row.user_id, "program_id": app_row.program_id,
                "status": app_row.status, "deadline": app_row.deadline, "intake": app_row.intake,
                "notes": app_row.notes,
            },
            program=program,
            documents=[
                {"id": d.id, "filename": d.filename, "detected_type": d.detected_type,
                 "declared_type": d.declared_type, "readability": d.readability,
                 "text_extractable": d.text_extractable, "extracted_facts": d.extracted_facts}
                for d in db.execute(select(Document).where(Document.user_id == user_id)).scalars().all()
            ],
        )


def next_steps(user_id: str, application_id: str) -> dict[str, Any]:
    """Deterministic next-action list derived from checklist + tasks + deadline."""
    ctx = load_application_context(user_id, application_id)
    if not ctx.get("ok"):
        return ctx

    gaps = analyse_documents(user_id, application_id)
    with session_scope() as db:
        tasks = db.execute(
            select(ApplicationTask).where(ApplicationTask.application_id == application_id)
            .order_by(ApplicationTask.due_date)
        ).scalars().all()
        app_row = db.get(Application, application_id)

    steps: list[str] = []
    app_status = app_row.status if app_row else "shortlisted"

    if gaps["readiness_percent"] < 100:
        for item in gaps["attention"][:4]:
            steps.append(f"Upload or confirm: {item['label']} ({item['reason']})")
    else:
        steps.append("All required documents are uploaded — review them once more before submitting.")

    todo = [t for t in tasks if t.status != "done"]
    if todo:
        soonest = sorted(todo, key=lambda t: (t.due_date is None, t.due_date or ""))[:2]
        for t in soonest:
            due = f" (due {t.due_date})" if t.due_date else ""
            steps.append(f"Task: {t.title}{due}")

    if app_status == "preparing_documents" and gaps["readiness_percent"] == 100:
        steps.append("Documents are ready — move your application to Ready to Apply.")
    if app_status == "ready_to_apply":
        steps.append("Submit the application on the official portal, then mark it as Submitted.")
    if app_status == "submitted":
        steps.append("Submission recorded. Monitor the portal for the decision and any document requests.")

    # deadline pressure
    if app_row and app_row.deadline:
        from datetime import date, datetime
        try:
            d = datetime.strptime(app_row.deadline[:10], "%Y-%m-%d").date()
            days = (d - date.today()).days
            if 0 <= days <= 30:
                steps.insert(0, f"Deadline is in {days} days ({app_row.deadline}). Prioritise submission steps.")
            elif days < 0:
                steps.insert(0, f"The published deadline ({app_row.deadline}) has passed — confirm whether a new "
                                "intake or deadline is available on the official page.")
        except ValueError:
            pass

    return _ok(steps=steps[:8], application_status=app_status,
               readiness_percent=gaps["readiness_percent"])


AGENT2_TOOLS = {
    "build_checklist": build_checklist,
    "save_checklist": save_checklist,
    "analyse_documents": analyse_documents,
    "sync_checklist_status": sync_checklist_status,
    "generate_timeline": generate_timeline,
    "load_application_context": load_application_context,
    "next_steps": next_steps,
}


# --------------------------------------------------------------------------- FastMCP server
def build_server():
    from fastmcp import FastMCP

    mcp = FastMCP(
        "studypath-agent2-planning",
        instructions=(
            "Application planning tools for StudyPath: programme-specific checklists, document gap "
            "analysis, deadline-driven timelines and next-step recommendations."
        ),
    )
    for name, fn in AGENT2_TOOLS.items():
        mcp.tool(fn, name=name, description=(fn.__doc__ or "").strip())
    return mcp
