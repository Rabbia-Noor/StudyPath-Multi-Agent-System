"""Applications, documents, SOP/CV, dashboard (Module 4 + final dashboard)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.agent2_workflow import run_agent2
from app.api.deps import current_user
from app.db.base import get_db
from app.db.models import SopDraft, User
from app.mcp_server.server2 import analyse_documents as analyse_documents_tool
from app.mcp_server.server2 import next_steps as next_steps_tool
from app.schemas import (
    ApplicationCreate,
    ApplicationDetailOut,
    ApplicationOut,
    ApplicationStatusIn,
    ChecklistItemOut,
    ChecklistUpdateIn,
    CvReviewOut,
    DashboardOut,
    DocumentOut,
    GapAnalysisOut,
    ProgramOut,
    SopDraftOut,
    SopGenerateIn,
    SopSaveIn,
    TaskOut,
    TaskUpdateIn,
    UniversityOut,
)
from app.services import applications as apps_svc
from app.services import catalog as catalog_svc
from app.services import documents as docs_svc
from app.services import sop as sop_svc
from app.services import users as users_svc

router = APIRouter(prefix="/api", tags=["applications"])


# --------------------------------------------------------------------------- applications CRUD
@router.get("/applications")
def list_applications(user: User = Depends(current_user),
                      db: Session = Depends(get_db)) -> dict[str, Any]:
    out = []
    for row in apps_svc.list_applications(db, user.id):
        program = catalog_svc.get_program(row.program_id, db)
        tasks = apps_svc.tasks_for(db, row.id)
        checklist = apps_svc.checklist_for(db, row.id)
        required = [c for c in checklist if c.required]
        ready = [c for c in required if c.status in ("uploaded", "not_applicable", "will_provide_later")]
        out.append({
            "application": ApplicationOut.model_validate(row).model_dump(),
            "program": program,
            "tasks_total": len(tasks),
            "tasks_done": len([t for t in tasks if t.status == "done"]),
            "documents_ready": len(ready),
            "documents_required": len(required),
            "readiness_percent": int(round(100 * len(ready) / len(required))) if required else 0,
        })
    return {"count": len(out), "items": out}


@router.post("/applications", response_model=ApplicationOut, status_code=201)
def create_application(payload: ApplicationCreate, user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> ApplicationOut:
    try:
        row = apps_svc.create_application(db, user.id, payload.program_id, payload.intake)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return ApplicationOut.model_validate(row)


@router.get("/applications/{application_id}", response_model=ApplicationDetailOut)
def application_detail(application_id: str, user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> ApplicationDetailOut:
    row = apps_svc.get_application(db, user.id, application_id)
    if row is None:
        raise HTTPException(404, "Application not found")
    program = catalog_svc.get_program(row.program_id, db) or {}
    tasks = apps_svc.tasks_for(db, row.id)
    checklist = apps_svc.checklist_for(db, row.id)
    gap = analyse_documents_tool(user.id, row.id)
    steps = next_steps_tool(user.id, row.id)

    return ApplicationDetailOut(
        application=ApplicationOut.model_validate(row),
        program=ProgramOut.model_validate(program),
        university=UniversityOut(
            id=program.get("university_id", ""), name=program.get("university_name", ""),
            country=program.get("country", ""), city=program.get("city"),
            website=program.get("website"), is_public=program.get("is_public"),
            ranking_note=program.get("ranking_note"),
        ),
        tasks=[TaskOut.model_validate(t) for t in tasks],
        checklist=[ChecklistItemOut.model_validate(c) for c in checklist],
        documents=[DocumentOut.model_validate(d) for d in docs_svc.list_documents(db, user.id)],
        readiness=gap,
        next_steps=steps.get("steps", []) if isinstance(steps, dict) else [],
    )


@router.post("/applications/{application_id}/plan", response_model=ApplicationDetailOut)
async def generate_plan(application_id: str, user: User = Depends(current_user),
                        db: Session = Depends(get_db)) -> ApplicationDetailOut:
    """Run Agent 2 for this application (checklist + timeline + readiness)."""
    row = apps_svc.get_application(db, user.id, application_id)
    if row is None:
        raise HTTPException(404, "Application not found")

    state = await run_agent2(user_id=user.id, application_id=application_id)
    trace = state.get("trace") or []
    duration = sum(t.get("ms", 0) for t in trace)

    row = apps_svc.get_application(db, user.id, application_id)
    if row is not None:
        from datetime import datetime, timezone
        row.plan_generated_at = datetime.now(timezone.utc)
        if row.status == "shortlisted":
            row.status = "preparing_documents"
        db.commit()

    apps_svc.log(db, user.id, "agent2", "application_plan_generated",
                 {"application_id": application_id, "trace": trace}, duration_ms=duration)
    return application_detail(application_id, user, db)


@router.patch("/applications/{application_id}/status", response_model=ApplicationOut)
def set_status(application_id: str, payload: ApplicationStatusIn,
               user: User = Depends(current_user), db: Session = Depends(get_db)) -> ApplicationOut:
    try:
        row = apps_svc.update_status(db, user.id, application_id, payload.status, payload.notes)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return ApplicationOut.model_validate(row)


@router.delete("/applications/{application_id}")
def delete_application(application_id: str, user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"deleted": apps_svc.delete_application(db, user.id, application_id)}


@router.get("/applications/{application_id}/gaps", response_model=GapAnalysisOut)
def gap_analysis(application_id: str, user: User = Depends(current_user),
                 db: Session = Depends(get_db)) -> GapAnalysisOut:
    if apps_svc.get_application(db, user.id, application_id) is None:
        raise HTTPException(404, "Application not found")
    result = analyse_documents_tool(user.id, application_id)
    return GapAnalysisOut(
        application_id=application_id,
        readiness_percent=result.get("readiness_percent", 0),
        ready=result.get("ready", 0),
        required_total=result.get("required_total", 0),
        items=result.get("items", []),
        attention=result.get("attention", []),
    )


# --------------------------------------------------------------------------- tasks
@router.patch("/tasks/{task_id}", response_model=TaskOut)
def patch_task(task_id: str, payload: TaskUpdateIn, user: User = Depends(current_user),
               db: Session = Depends(get_db)) -> TaskOut:
    try:
        task = apps_svc.update_task(db, user.id, task_id, **payload.model_dump())
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return TaskOut.model_validate(task)


@router.patch("/checklist/{item_id}", response_model=ChecklistItemOut)
def patch_checklist(item_id: str, payload: ChecklistUpdateIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> ChecklistItemOut:
    try:
        item = apps_svc.update_checklist_item(
            db, user.id, item_id, payload.status, payload.note, payload.document_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return ChecklistItemOut.model_validate(item)


# --------------------------------------------------------------------------- documents
@router.get("/documents", response_model=list[DocumentOut])
def list_documents(user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> list[DocumentOut]:
    return [DocumentOut.model_validate(d) for d in docs_svc.list_documents(db, user.id)]


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload_document(file: UploadFile = File(...), declared_type: str | None = Form(None),
                          user: User = Depends(current_user),
                          db: Session = Depends(get_db)) -> DocumentOut:
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(413, "File is larger than 20 MB")
    doc = docs_svc.store_document(db, user.id, file.filename or "upload.bin", content,
                                  file.content_type, declared_type)
    apps_svc.log(db, user.id, "api", "document_uploaded",
                 {"document_id": doc.id, "detected_type": doc.detected_type})
    return DocumentOut.model_validate(doc)


@router.get("/documents/{document_id}/download")
def download_document(document_id: str, user: User = Depends(current_user),
                      db: Session = Depends(get_db)):
    doc = db.get(docs_svc.Document, document_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(404, "Document not found")
    return FileResponse(doc.stored_path, filename=doc.filename)


@router.delete("/documents/{document_id}")
def delete_document(document_id: str, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> dict[str, Any]:
    return {"deleted": docs_svc.delete_document(db, user.id, document_id)}


@router.get("/documents/types")
def document_types() -> dict[str, Any]:
    return {"types": [{"value": t, "label": docs_svc.DOC_LABELS[t]} for t in docs_svc.DOC_TYPES]}


# --------------------------------------------------------------------------- SOP / CV
@router.post("/sop/generate", response_model=SopDraftOut)
async def sop_generate(payload: SopGenerateIn, user: User = Depends(current_user),
                       db: Session = Depends(get_db)) -> SopDraftOut:
    program = None
    if payload.program_id:
        program = catalog_svc.get_program(payload.program_id, db)
    elif payload.application_id:
        row = apps_svc.get_application(db, user.id, payload.application_id)
        if row is None:
            raise HTTPException(404, "Application not found")
        program = catalog_svc.get_program(row.program_id, db)
    if program is None:
        raise HTTPException(404, "Programme not found")

    facts = {**(payload.facts or {})}
    profile = users_svc.profile_to_dict(users_svc.get_profile_row(db, user.id))
    facts.setdefault("degree", profile.get("degree"))
    facts.setdefault("major", profile.get("major"))
    facts.setdefault("cgpa", profile.get("cgpa"))
    facts.setdefault("full_name", user.full_name)

    result = await sop_svc.generate_draft(program, facts, use_llm=payload.use_llm)
    draft = SopDraft(
        user_id=user.id, application_id=payload.application_id,
        title=f"Statement of Purpose — {program['name']}",
        outline=result["outline"], content=result["content"],
        input_facts=facts, generator=result["generator"],
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return SopDraftOut.model_validate(sop_svc.draft_to_dict(draft))


@router.get("/sop/drafts", response_model=list[SopDraftOut])
def sop_list(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[SopDraftOut]:
    rows = db.query(SopDraft).filter(SopDraft.user_id == user.id).order_by(
        SopDraft.created_at.desc()).all()
    return [SopDraftOut.model_validate(sop_svc.draft_to_dict(r)) for r in rows]


@router.put("/sop/drafts/{draft_id}", response_model=SopDraftOut)
def sop_save(draft_id: str, payload: SopSaveIn, user: User = Depends(current_user),
             db: Session = Depends(get_db)) -> SopDraftOut:
    row = db.get(SopDraft, draft_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(404, "Draft not found")
    row.content = payload.content
    row.approved = payload.approved
    db.commit()
    db.refresh(row)
    return SopDraftOut.model_validate(sop_svc.draft_to_dict(row))


@router.get("/cv/review", response_model=CvReviewOut)
def cv_review(document_id: str = Query(...), user: User = Depends(current_user),
              db: Session = Depends(get_db)) -> CvReviewOut:
    doc = db.get(docs_svc.Document, document_id)
    if doc is None or doc.user_id != user.id:
        raise HTTPException(404, "Document not found")
    if not doc.extracted_text:
        raise HTTPException(400, "This file has no extractable text (image or unreadable PDF).")
    return CvReviewOut(**docs_svc.review_cv(doc.extracted_text))


# --------------------------------------------------------------------------- dashboard
@router.get("/dashboard", response_model=DashboardOut)
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)) -> DashboardOut:
    completion = users_svc.completion(db, user.id)
    apps = apps_svc.list_applications(db, user.id)
    by_status: dict[str, int] = {}
    for a in apps:
        by_status[a.status] = by_status.get(a.status, 0) + 1

    run = apps_svc.latest_run(db, user.id)
    latest = None
    if run is not None:
        latest = {
            "run_id": run.id, "created_at": run.created_at.isoformat() if run.created_at else None,
            "returned": run.returned, "duration_ms": run.duration_ms,
            "candidates_considered": run.candidates_considered,
            "countries": (run.search_preferences or {}).get("preferred_countries", []),
            "field": (run.search_preferences or {}).get("desired_field"),
        }

    return DashboardOut(
        user=user, completion=completion,
        saved_count=len(apps_svc.saved_rows(db, user.id)),
        applications_by_status=by_status,
        upcoming_deadlines=apps_svc.upcoming_deadlines(db, user.id),
        pending_tasks=apps_svc.pending_tasks(db, user.id),
        latest_run=latest,
        document_count=len(docs_svc.list_documents(db, user.id)),
        recent_activity=apps_svc.recent_activity(db, user.id),
    )
