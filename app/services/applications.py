"""Applications service: create/track applications, tasks, checklists, dashboard."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    ActivityLog,
    Application,
    ApplicationTask,
    Document,
    DocumentRequirement,
    ExcludedProgram,
    Recommendation,
    RecommendationRun,
    SavedProgram,
)
from app.services import catalog as catalog_svc

STATUSES = [
    "shortlisted", "preparing_documents", "ready_to_apply", "submitted",
    "under_review", "interview", "accepted", "rejected", "withdrawn",
]
STATUS_LABELS = {
    "shortlisted": "Shortlisted",
    "preparing_documents": "Preparing documents",
    "ready_to_apply": "Ready to apply",
    "submitted": "Submitted",
    "under_review": "Under review",
    "interview": "Interview / additional info",
    "accepted": "Accepted",
    "rejected": "Rejected",
    "withdrawn": "Withdrawn",
}
TERMINAL = {"accepted", "rejected", "withdrawn"}

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "shortlisted": {"preparing_documents", "ready_to_apply", "withdrawn"},
    "preparing_documents": {"ready_to_apply", "shortlisted", "withdrawn"},
    "ready_to_apply": {"submitted", "preparing_documents", "withdrawn"},
    "submitted": {"under_review", "interview", "accepted", "rejected", "withdrawn"},
    "under_review": {"interview", "accepted", "rejected", "withdrawn"},
    "interview": {"accepted", "rejected", "under_review", "withdrawn"},
    "accepted": {"withdrawn"},
    "rejected": {"withdrawn"},
    "withdrawn": {"shortlisted"},
}


def log(db: Session, user_id: str | None, actor: str, action: str, detail: dict | None = None,
        duration_ms: int | None = None) -> None:
    db.add(ActivityLog(user_id=user_id, actor=actor, action=action, detail=detail or {},
                       duration_ms=duration_ms))
    db.commit()


# --------------------------------------------------------------------------- saved / excluded
def save_program(db: Session, user_id: str, program_id: str,
                 recommendation_id: str | None = None, bucket: str | None = None) -> SavedProgram:
    existing = db.execute(
        select(SavedProgram).where(SavedProgram.user_id == user_id,
                                   SavedProgram.program_id == program_id)
    ).scalars().first()
    if existing:
        return existing
    row = SavedProgram(user_id=user_id, program_id=program_id,
                       recommendation_id=recommendation_id, bucket_at_save=bucket)
    db.add(row)
    # saving a program removes any earlier exclusion
    for ex in db.execute(
        select(ExcludedProgram).where(ExcludedProgram.user_id == user_id,
                                      ExcludedProgram.program_id == program_id)
    ).scalars().all():
        db.delete(ex)
    db.commit()
    db.refresh(row)
    return row


def unsave_program(db: Session, user_id: str, program_id: str) -> bool:
    row = db.execute(
        select(SavedProgram).where(SavedProgram.user_id == user_id,
                                   SavedProgram.program_id == program_id)
    ).scalars().first()
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True


def exclude_program(db: Session, user_id: str, program_id: str, reason: str | None = None) -> None:
    if db.execute(select(ExcludedProgram).where(
            ExcludedProgram.user_id == user_id, ExcludedProgram.program_id == program_id)
    ).scalars().first():
        return
    db.add(ExcludedProgram(user_id=user_id, program_id=program_id, reason=reason))
    db.commit()


def excluded_ids(db: Session, user_id: str) -> set[str]:
    return set(db.execute(
        select(ExcludedProgram.program_id).where(ExcludedProgram.user_id == user_id)
    ).scalars().all())


def saved_rows(db: Session, user_id: str) -> list[SavedProgram]:
    return list(db.execute(
        select(SavedProgram).where(SavedProgram.user_id == user_id)
        .order_by(SavedProgram.created_at.desc())
    ).scalars().all())


# --------------------------------------------------------------------------- applications
def get_application(db: Session, user_id: str, application_id: str) -> Application | None:
    row = db.get(Application, application_id)
    if row is None or row.user_id != user_id:
        return None
    return row


def get_by_program(db: Session, user_id: str, program_id: str) -> Application | None:
    return db.execute(
        select(Application).where(Application.user_id == user_id,
                                  Application.program_id == program_id)
    ).scalars().first()


def create_application(db: Session, user_id: str, program_id: str,
                       intake: str | None = None) -> Application:
    """Create the application record. Does NOT generate the plan — that is Agent 2's job
    and runs only when the student asks for it."""
    program = catalog_svc.get_program(program_id, db)
    if program is None:
        raise ValueError("program_not_found")

    existing = get_by_program(db, user_id, program_id)
    if existing:
        return existing

    row = Application(
        user_id=user_id, program_id=program_id, status="shortlisted",
        deadline=program.get("application_deadline"),
        intake=intake or (program.get("intakes") or [None])[0],
        requirement_snapshot={
            "program": {k: v for k, v in program.items()
                        if k not in ("requirements", "scholarships", "sources")},
            "requirements": program.get("requirements") or [],
            "captured_at": program.get("last_verified"),
        },
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log(db, user_id, "api", "application_created",
        {"application_id": row.id, "program_id": program_id})
    return row


def update_status(db: Session, user_id: str, application_id: str, new_status: str,
                  notes: str | None = None) -> Application:
    row = get_application(db, user_id, application_id)
    if row is None:
        raise ValueError("application_not_found")
    if new_status not in STATUSES:
        raise ValueError("invalid_status")
    if new_status != row.status and new_status not in _ALLOWED_TRANSITIONS.get(row.status, set()):
        raise ValueError(f"transition_not_allowed:{row.status}->{new_status}")

    row.status = new_status
    if notes is not None:
        row.notes = notes
    if new_status == "submitted" and row.submitted_at is None:
        row.submitted_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(row)
    log(db, user_id, "api", "application_status_changed", {
        "application_id": row.id, "from": new_status, "to": new_status})
    return row


def delete_application(db: Session, user_id: str, application_id: str) -> bool:
    row = get_application(db, user_id, application_id)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True


def list_applications(db: Session, user_id: str) -> list[Application]:
    return list(db.execute(
        select(Application).where(Application.user_id == user_id)
        .order_by(Application.created_at.desc())
    ).scalars().all())


def tasks_for(db: Session, application_id: str) -> list[ApplicationTask]:
    return list(db.execute(
        select(ApplicationTask).where(ApplicationTask.application_id == application_id)
        .order_by(ApplicationTask.order_index, ApplicationTask.due_date)
    ).scalars().all())


def checklist_for(db: Session, application_id: str) -> list[DocumentRequirement]:
    return list(db.execute(
        select(DocumentRequirement).where(DocumentRequirement.application_id == application_id)
        .order_by(DocumentRequirement.required.desc(), DocumentRequirement.doc_type)
    ).scalars().all())


def update_task(db: Session, user_id: str, task_id: str, **changes: Any) -> ApplicationTask:
    task = db.get(ApplicationTask, task_id)
    if task is None:
        raise ValueError("task_not_found")
    app_row = db.get(Application, task.application_id)
    if app_row is None or app_row.user_id != user_id:
        raise ValueError("task_not_found")

    for key in ("status", "due_date", "title", "description"):
        if key in changes and changes[key] is not None:
            setattr(task, key, changes[key])
    db.commit()
    db.refresh(task)

    if task.status == "done" and app_row.status == "shortlisted":
        # progress the application automatically when the student starts working
        app_row.status = "preparing_documents"
        db.commit()
    return task


def update_checklist_item(db: Session, user_id: str, item_id: str, status: str,
                          note: str | None = None, document_id: str | None = None) -> DocumentRequirement:
    item = db.get(DocumentRequirement, item_id)
    if item is None:
        raise ValueError("checklist_item_not_found")
    app_row = db.get(Application, item.application_id)
    if app_row is None or app_row.user_id != user_id:
        raise ValueError("checklist_item_not_found")

    item.status = status
    if note is not None:
        item.note = note
    if document_id is not None:
        doc = db.get(Document, document_id)
        if doc is None or doc.user_id != user_id:
            raise ValueError("document_not_found")
        item.document_id = document_id
    db.commit()
    db.refresh(item)
    return item


# --------------------------------------------------------------------------- dashboard
def latest_run(db: Session, user_id: str) -> RecommendationRun | None:
    return db.execute(
        select(RecommendationRun).where(RecommendationRun.user_id == user_id)
        .order_by(RecommendationRun.created_at.desc())
    ).scalars().first()


def upcoming_deadlines(db: Session, user_id: str, limit: int = 5) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for app_row in list_applications(db, user_id):
        if app_row.status in TERMINAL or not app_row.deadline:
            continue
        program = catalog_svc.get_program(app_row.program_id, db)
        if not program:
            continue
        days = None
        try:
            from datetime import date
            d = datetime.strptime(app_row.deadline[:10], "%Y-%m-%d").date()
            days = (d - date.today()).days
        except ValueError:
            pass
        out.append({
            "application_id": app_row.id, "program_id": app_row.program_id,
            "programme": f"{program['name']} — {program['university_name']}",
            "deadline": app_row.deadline, "days_left": days, "status": app_row.status,
        })
    out.sort(key=lambda x: (x["days_left"] is None, x["days_left"] if x["days_left"] is not None else 9999))
    return out[:limit]


def pending_tasks(db: Session, user_id: str, limit: int = 8) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for app_row in list_applications(db, user_id):
        if app_row.status in TERMINAL:
            continue
        program = catalog_svc.get_program(app_row.program_id, db)
        for task in tasks_for(db, app_row.id):
            if task.status == "done":
                continue
            out.append({
                "task_id": task.id, "application_id": app_row.id,
                "programme": f"{program['name']} — {program['university_name']}" if program else "",
                "title": task.title, "due_date": task.due_date, "status": task.status,
                "category": task.category,
            })
    out.sort(key=lambda x: (x["due_date"] is None, x["due_date"] or ""))
    return out[:limit]


def recent_activity(db: Session, user_id: str, limit: int = 8) -> list[dict[str, Any]]:
    rows = db.execute(
        select(ActivityLog).where(ActivityLog.user_id == user_id)
        .order_by(ActivityLog.created_at.desc()).limit(limit)
    ).scalars().all()
    return [{"actor": r.actor, "action": r.action, "detail": r.detail,
             "at": r.created_at.isoformat() if r.created_at else None} for r in rows]


def recommendations_for_run(db: Session, run_id: str) -> list[Recommendation]:
    return list(db.execute(
        select(Recommendation).where(Recommendation.run_id == run_id)
    ).scalars().all())
