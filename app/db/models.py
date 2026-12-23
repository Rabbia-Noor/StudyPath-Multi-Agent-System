"""StudyPath database schema (SQLAlchemy 2.0).

Design rules baked into this schema (from the project blueprint):

1. UNIVERSITY CATALOG is separate from RECOMMENDATIONS is separate from APPLICATIONS.
   - `programs` / `program_requirements` / `scholarships` are *catalog* data with
     verification metadata (source url + last_verified).
   - `recommendations` are *results* frozen at a point in time: they store a
     `requirement_snapshot` so a later catalog edit never rewrites history.
   - `applications` are the *student's own* application progress, independent of
     both of the above.
2. Requirements are stored at PROGRAM level, not university level.
3. One student -> one profile, many recommendations, many saved programs, many apps.
4. Agent 2 only creates work when the student explicitly selects a program.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return uuid.uuid4().hex


def _now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


# ---------------------------------------------------------------------------
# Module 1 — Student Management (Member 1)
# ---------------------------------------------------------------------------
class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="student")

    # --- account details (Module 1, "student account information") -----------
    # Kept on the user row, not the profile row: they describe the account (how
    # the student signs in / where StudyPath reaches them), not their academics.
    phone: Mapped[str | None] = mapped_column(String(40))
    country: Mapped[str | None] = mapped_column(String(80))          # where they live now
    date_of_birth: Mapped[str | None] = mapped_column(String(20))    # ISO date, optional
    preferred_language: Mapped[str] = mapped_column(String(40), default="English")

    profile: Mapped["StudentProfile | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    preferences: Mapped["StudentPreference | None"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class StudentProfile(Base, TimestampMixin):
    """Structured academic profile. This is the primary input for Agent 1."""

    __tablename__ = "student_profiles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # --- Academic background ---
    degree: Mapped[str | None] = mapped_column(String(80))              # BS, BSc, BE, MSc...
    major: Mapped[str | None] = mapped_column(String(160))             # Computer Science
    university_name: Mapped[str | None] = mapped_column(String(200))
    cgpa: Mapped[float | None] = mapped_column(Float)                  # value on cgpa_scale
    cgpa_scale: Mapped[float] = mapped_column(Float, default=4.0)      # 4.0 / 5.0 / 10.0 / 100
    graduation_year: Mapped[int | None] = mapped_column(Integer)
    specialization: Mapped[str | None] = mapped_column(String(300))

    # --- Language & qualifications ---
    ielts: Mapped[float | None] = mapped_column(Float)
    toefl: Mapped[int | None] = mapped_column(Integer)
    other_language_test: Mapped[str | None] = mapped_column(String(120))
    gre: Mapped[int | None] = mapped_column(Integer)
    gmat: Mapped[int | None] = mapped_column(Integer)
    work_experience_years: Mapped[float | None] = mapped_column(Float, default=0.0)
    research_experience: Mapped[str | None] = mapped_column(Text)

    # --- free-form notes the student wants the agents to know ---
    custom_instructions: Mapped[str | None] = mapped_column(Text)

    user: Mapped[User] = relationship(back_populates="profile")


class StudentPreference(Base, TimestampMixin):
    """Study preferences + financial constraints. Balanced against the profile."""

    __tablename__ = "student_preferences"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    desired_degree: Mapped[str | None] = mapped_column(String(60), default="Masters")
    desired_field: Mapped[str | None] = mapped_column(String(160))
    preferred_countries: Mapped[list] = mapped_column(JSON, default=list)
    preferred_intake: Mapped[str | None] = mapped_column(String(40), default="Flexible")
    program_duration_years: Mapped[float | None] = mapped_column(Float)
    study_mode: Mapped[str | None] = mapped_column(String(40), default="On-campus")

    tuition_budget_annual: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="EUR")
    living_budget_annual: Mapped[float | None] = mapped_column(Float)

    scholarship_preference: Mapped[str] = mapped_column(
        String(40), default="Any available funding"
    )  # Fully funded preferred | Partial scholarship acceptable | Self-funded is also possible | Any available funding
    needs_funding: Mapped[bool] = mapped_column(Boolean, default=False)

    user: Mapped[User] = relationship(back_populates="preferences")


# ---------------------------------------------------------------------------
# Module 2 — University Research & Discovery (Member 2)
# ---------------------------------------------------------------------------
class University(Base, TimestampMixin):
    __tablename__ = "universities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)   # slug, e.g. "tum-germany"
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    country: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    city: Mapped[str | None] = mapped_column(String(120))
    website: Mapped[str | None] = mapped_column(String(400))
    is_public: Mapped[bool | None] = mapped_column(Boolean)
    ranking_note: Mapped[str | None] = mapped_column(String(200))

    programs: Mapped[list["Program"]] = relationship(
        back_populates="university", cascade="all, delete-orphan"
    )


class Program(Base, TimestampMixin):
    """One taught programme (programme-level requirements, never university-level)."""

    __tablename__ = "programs"
    __table_args__ = (UniqueConstraint("university_id", "name", name="uq_program_uni_name"),)

    id: Mapped[str] = mapped_column(String(80), primary_key=True)   # slug
    university_id: Mapped[str] = mapped_column(
        ForeignKey("universities.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    degree_level: Mapped[str] = mapped_column(String(60), nullable=False, index=True)  # Masters / PhD / Bachelors
    field: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    duration_years: Mapped[float | None] = mapped_column(Float)
    study_mode: Mapped[str] = mapped_column(String(40), default="On-campus")
    language_of_instruction: Mapped[str] = mapped_column(String(60), default="English")

    annual_tuition: Mapped[float | None] = mapped_column(Float) 
    tuition_min: Mapped[float | None] = mapped_column(Float)
    tuition_max: Mapped[float | None] = mapped_column(Float)
    tuition_category: Mapped[str | None] = mapped_column(String(40))     # for international students
    currency: Mapped[str] = mapped_column(String(8), default="EUR")

    application_deadline: Mapped[str | None] = mapped_column(String(80))   # ISO date or "Rolling"
    intakes: Mapped[list] = mapped_column(JSON, default=list)              # ["Fall 2027", ...]
    application_fee: Mapped[float | None] = mapped_column(Float)
    application_portal: Mapped[str | None] = mapped_column(String(400))

    # provenance — every catalog row must be traceable
    official_program_url: Mapped[str | None] = mapped_column(String(400))
    official_requirements_url: Mapped[str | None] = mapped_column(String(400))
    source_type: Mapped[str] = mapped_column(String(40), default="official")   # official | directory | manual
    last_verified: Mapped[str | None] = mapped_column(String(40))              # ISO date
    verification_note: Mapped[str | None] = mapped_column(Text)
    data_quality: Mapped[str] = mapped_column(String(20), default="verified")  # verified | needs_verification

    university: Mapped[University] = relationship(back_populates="programs")
    requirements: Mapped[list["ProgramRequirement"]] = relationship(
        back_populates="program", cascade="all, delete-orphan"
    )
    scholarships: Mapped[list["Scholarship"]] = relationship(
        back_populates="program", cascade="all, delete-orphan"
    )


class ProgramRequirement(Base, TimestampMixin):
    """Requirements ordered by `priority`: mandatory first, then preferred."""

    __tablename__ = "program_requirements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    # kind in {min_cgpa, required_degree, required_field, ielts, toefl,
    #          gre, gmat, work_experience, portfolio, interview, other}
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    value: Mapped[str | None] = mapped_column(String(200))
    numeric_value: Mapped[float | None] = mapped_column(Float)
    priority: Mapped[str] = mapped_column(String(20), default="mandatory")  # mandatory | preferred
    verified: Mapped[bool] = mapped_column(Boolean, default=True)
    note: Mapped[str | None] = mapped_column(Text)

    program: Mapped[Program] = relationship(back_populates="requirements")


class Scholarship(Base, TimestampMixin):
    __tablename__ = "scholarships"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    coverage: Mapped[str] = mapped_column(String(60), default="partial")  # full | partial | tuition_waiver | stipend
    amount_per_year: Mapped[float | None] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(8), default="EUR")
    eligibility: Mapped[str | None] = mapped_column(Text)
    min_cgpa: Mapped[float | None] = mapped_column(Float)
    deadline: Mapped[str | None] = mapped_column(String(80))
    requires_separate_application: Mapped[bool] = mapped_column(Boolean, default=False)
    url: Mapped[str | None] = mapped_column(String(400))

    program: Mapped[Program] = relationship(back_populates="scholarships")


class Source(Base, TimestampMixin):
    """Evidence ledger: every scraped/verified URL lives here."""

    __tablename__ = "sources"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    program_id: Mapped[str | None] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), index=True
    )
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), default="official")
    title: Mapped[str | None] = mapped_column(String(300))
    last_verified: Mapped[str | None] = mapped_column(String(40))
    notes: Mapped[str | None] = mapped_column(Text)


# ---------------------------------------------------------------------------
# Module 3 — Eligibility & Recommendations (Member 3)
# ---------------------------------------------------------------------------
class Recommendation(Base, TimestampMixin):
    """Frozen result of comparing a profile snapshot against a program snapshot."""

    __tablename__ = "recommendations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    eligibility: Mapped[str] = mapped_column(String(30), nullable=False)
    # eligible | potentially_eligible | not_eligible
    bucket: Mapped[str] = mapped_column(String(20), default="target")       # ambitious | target | safer | excluded
    score: Mapped[float] = mapped_column(Float, default=0.0)                # 0-100 ranking score
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    checks: Mapped[list] = mapped_column(JSON, default=list)                # per-requirement results
    reasons: Mapped[list] = mapped_column(JSON, default=list)               # human readable "why"
    missing_info: Mapped[list] = mapped_column(JSON, default=list)
    estimated_annual_cost: Mapped[float | None] = mapped_column(Float)
    cost_currency: Mapped[str | None] = mapped_column(String(8))
    scholarship_matches: Mapped[list] = mapped_column(JSON, default=list)

    # provenance snapshot: catalog edits must NOT rewrite past results
    requirement_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    profile_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    prompt_snapshot: Mapped[str | None] = mapped_column(Text)

    explanation_source: Mapped[str] = mapped_column(String(20), default="template")  # template | llm
    run_duration_ms: Mapped[int | None] = mapped_column(Integer)

    program: Mapped[Program] = relationship()


class RecommendationRun(Base, TimestampMixin):
    __tablename__ = "recommendation_runs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    custom_instructions: Mapped[str | None] = mapped_column(Text)
    search_preferences: Mapped[dict] = mapped_column(JSON, default=dict)
    parsed_intent: Mapped[dict] = mapped_column(JSON, default=dict)
    candidates_considered: Mapped[int] = mapped_column(Integer, default=0)
    returned: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    trace: Mapped[list] = mapped_column(JSON, default=list)   # node-by-node timings
    status: Mapped[str] = mapped_column(String(20), default="completed")


class SavedProgram(Base, TimestampMixin):
    """Shortlist. Deleting a saved program never deletes an application."""

    __tablename__ = "saved_programs"
    __table_args__ = (UniqueConstraint("user_id", "program_id", name="uq_saved_user_program"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_id: Mapped[str | None] = mapped_column(
        ForeignKey("recommendations.id", ondelete="SET NULL")
    )
    bucket_at_save: Mapped[str | None] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(Text)

    program: Mapped[Program] = relationship()


class ExcludedProgram(Base, TimestampMixin):
    """A program the student explicitly rejected — never shown again."""

    __tablename__ = "excluded_programs"
    __table_args__ = (UniqueConstraint("user_id", "program_id", name="uq_excluded_user_program"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reason: Mapped[str | None] = mapped_column(String(300))


# ---------------------------------------------------------------------------
# Module 4 — Application Planning & Documents (Member 4)
# ---------------------------------------------------------------------------
class Application(Base, TimestampMixin):
    """One student's application to ONE program. Created only on explicit request."""

    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_id", "program_id", name="uq_app_user_program"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    program_id: Mapped[str] = mapped_column(
        ForeignKey("programs.id", ondelete="CASCADE"), nullable=False, index=True
    )

    status: Mapped[str] = mapped_column(String(40), default="shortlisted", index=True)
    # shortlisted | preparing_documents | ready_to_apply | submitted
    # under_review | interview | accepted | rejected | withdrawn

    deadline: Mapped[str | None] = mapped_column(String(80))
    intake: Mapped[str | None] = mapped_column(String(60))
    plan_generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)

    requirement_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)

    program: Mapped[Program] = relationship()
    tasks: Mapped[list["ApplicationTask"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )
    checklist: Mapped[list["DocumentRequirement"]] = relationship(
        back_populates="application", cascade="all, delete-orphan"
    )


class ApplicationTask(Base, TimestampMixin):
    __tablename__ = "application_tasks"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )

    title: Mapped[str] = mapped_column(String(240), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(40), default="general")
    # documents | test | essay | submission | followup | general
    due_date: Mapped[str | None] = mapped_column(String(40))       # ISO date
    offset_days_before_deadline: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="todo")  # todo | in_progress | done
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    auto_generated: Mapped[bool] = mapped_column(Boolean, default=True)

    application: Mapped[Application] = relationship(back_populates="tasks")


class DocumentRequirement(Base, TimestampMixin):
    """Per-application checklist row (derived from program requirements)."""

    __tablename__ = "document_requirements"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    application_id: Mapped[str] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), nullable=False, index=True
    )

    doc_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # transcript | degree_certificate | ielts | toefl | cv | sop | recommendation_letter
    # | passport | gre | gmat | application_form | portfolio | other
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    required: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(30), default="missing")
    # missing | uploaded | needs_review | not_applicable | will_provide_later
    note: Mapped[str | None] = mapped_column(Text)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("documents.id", ondelete="SET NULL")
    )

    application: Mapped[Application] = relationship(back_populates="checklist")


class Document(Base, TimestampMixin):
    """An uploaded student file. One document can satisfy several applications."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    filename: Mapped[str] = mapped_column(String(300), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    content_type: Mapped[str | None] = mapped_column(String(120))
    size_bytes: Mapped[int | None] = mapped_column(Integer)

    declared_type: Mapped[str | None] = mapped_column(String(40))    # what the student selected
    detected_type: Mapped[str | None] = mapped_column(String(40))    # what the extractor concluded
    detection_confidence: Mapped[float | None] = mapped_column(Float)

    text_extractable: Mapped[bool] = mapped_column(Boolean, default=False)
    extracted_chars: Mapped[int] = mapped_column(Integer, default=0)
    extracted_text: Mapped[str | None] = mapped_column(Text)
    extracted_facts: Mapped[dict] = mapped_column(JSON, default=dict)  # cgpa, ielts, name, pages...

    readability: Mapped[str] = mapped_column(String(30), default="unknown")  # ok | low | unreadable | unknown


class SopDraft(Base, TimestampMixin):
    __tablename__ = "sop_drafts"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    application_id: Mapped[str | None] = mapped_column(
        ForeignKey("applications.id", ondelete="CASCADE"), index=True
    )

    title: Mapped[str] = mapped_column(String(240), default="Statement of Purpose")
    outline: Mapped[list] = mapped_column(JSON, default=list)     # [{section, purpose, prompts, target_words}]
    content: Mapped[str | None] = mapped_column(Text)             # student-approved text
    input_facts: Mapped[dict] = mapped_column(JSON, default=dict)  # student-supplied, never invented
    generator: Mapped[str] = mapped_column(String(20), default="template")  # template | llm
    approved: Mapped[bool] = mapped_column(Boolean, default=False)


class ActivityLog(Base, TimestampMixin):
    """Lightweight audit trail — useful for demos and grading."""

    __tablename__ = "activity_log"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str | None] = mapped_column(String(32), index=True)
    actor: Mapped[str] = mapped_column(String(40), default="system")  # agent1 | agent2 | api | mcp | a2a
    action: Mapped[str] = mapped_column(String(120), nullable=False)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
