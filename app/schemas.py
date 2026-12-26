"""Pydantic schemas — API contracts and the shared LangGraph state shape."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

#: Shared password rule: one place, so register and change-password can never drift apart.
MIN_PASSWORD_LENGTH = 8


def _strip(v: Any) -> Any:
    """Trim surrounding whitespace on text input ('  Ali ' -> 'Ali'); leave other types alone."""
    return v.strip() if isinstance(v, str) else v


def _check_password_strength(v: str) -> str:
    if not v.strip():
        raise ValueError("password must not be blank")
    return v


def _iso_date_or_none(v: str | None, *, name: str) -> str | None:
    """Accept '' / None as 'not set'; otherwise require a real calendar date YYYY-MM-DD."""
    if v in (None, ""):
        return None
    try:
        datetime.strptime(v, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"{name} must be an ISO date (YYYY-MM-DD)") from exc
    return v

Eligibility = Literal["eligible", "potentially_eligible", "not_eligible"]
Bucket = Literal["ambitious", "target", "safer", "excluded"]
ApplicationStatus = Literal[
    "shortlisted",
    "preparing_documents",
    "ready_to_apply",
    "submitted",
    "under_review",
    "interview",
    "accepted",
    "rejected",
    "withdrawn",
]


# --------------------------------------------------------------------------- auth
class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)

    # runs BEFORE min_length, so "  A " (1 real character) is rejected, not accepted
    _trim_name = field_validator("full_name", mode="before")(_strip)
    _password_not_blank = field_validator("password")(_check_password_strength)


class LoginIn(BaseModel):
    email: EmailStr
    # max_length stops someone sending a 10 MB "password" to burn hashing time.
    # No minimum on purpose: old accounts created under the 6-character rule must still sign in.
    password: str = Field(min_length=1, max_length=128)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)

    _password_not_blank = field_validator("new_password")(_check_password_strength)

    @model_validator(mode="after")
    def _must_differ(self) -> "PasswordChangeIn":
        if self.current_password == self.new_password:
            raise ValueError("new password must be different from the current one")
        return self


class AccountUpdateIn(BaseModel):
    """Partial edit of the account itself. Only supplied fields are applied."""

    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    country: str | None = Field(default=None, max_length=80)
    date_of_birth: str | None = Field(default=None, max_length=20)
    preferred_language: str | None = Field(default=None, max_length=40)

    _trim_text = field_validator("full_name", "phone", "country", "preferred_language",
                                 mode="before")(_strip)

    @field_validator("phone")
    @classmethod
    def _phone_looks_like_a_phone(cls, v: str | None) -> str | None:
        if v and not all(ch.isdigit() or ch in "+-() ." for ch in v):
            raise ValueError("phone may contain only digits, spaces and + - ( ) .")
        return v

    @field_validator("date_of_birth")
    @classmethod
    def _dob_iso_or_none(cls, v: str | None) -> str | None:
        v = _iso_date_or_none(_strip(v), name="date_of_birth")
        if v is not None:
            born = datetime.strptime(v, "%Y-%m-%d").date()
            if born > date.today() or born.year < 1900:
                raise ValueError("date_of_birth is not a believable date")
        return v


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"
    #: everything StudyPath already knows about this student, so the first screen
    #: after sign-in needs no extra round-trips (see `users.build_account`).
    account: "AccountOut | None" = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    full_name: str
    email: str
    role: str
    created_at: datetime
    phone: str | None = None
    country: str | None = None
    date_of_birth: str | None = None
    preferred_language: str | None = None
    updated_at: datetime | None = None


class AccountOut(BaseModel):
    """One object with the account, the academic profile, preferences and the
    completion score. Returned by login/register and `/api/auth/me`."""

    user: UserOut
    profile: ProfileOut | None = None
    preferences: PreferenceOut | None = None
    completion: CompletionOut | None = None


# --------------------------------------------------------------------------- profile
class ProfileIn(BaseModel):
    """Partial update: only the fields present in the request body are applied.

    The profile page saves one tab at a time, so an "academic" save must not
    blank out IELTS scores or custom instructions that were filled in earlier.
    Clearing a field is still possible -- send it explicitly as ``null``.
    """

    degree: str | None = Field(default=None, max_length=60)
    major: str | None = Field(default=None, max_length=160)
    university_name: str | None = Field(default=None, max_length=200)
    cgpa: float | None = Field(default=None, ge=0, le=100)
    # No default on purpose. A default of 4.0 would make "I only sent my CGPA" look like
    # "my scale is 4.0", and the cross-check below would wrongly reject a 10-point CGPA.
    # The service layer checks the CGPA against the *stored* scale when this is absent.
    cgpa_scale: float | None = Field(default=None, gt=0, le=100)
    graduation_year: int | None = Field(default=None, ge=1980, le=2040)
    specialization: str | None = Field(default=None, max_length=160)
    ielts: float | None = Field(default=None, ge=0, le=9)
    toefl: int | None = Field(default=None, ge=0, le=120)
    other_language_test: str | None = Field(default=None, max_length=120)
    gre: int | None = Field(default=None, ge=0, le=340)
    gmat: int | None = Field(default=None, ge=0, le=805)
    work_experience_years: float | None = Field(default=None, ge=0, le=60)
    research_experience: str | None = Field(default=None, max_length=2000)
    custom_instructions: str | None = Field(default=None, max_length=2000)

    _trim_text = field_validator(
        "degree", "major", "university_name", "specialization", "other_language_test",
        mode="before")(_strip)

    @model_validator(mode="after")
    def _cgpa_fits_its_scale(self) -> "ProfileIn":
        # Only when BOTH were sent in the same request. Otherwise users.update_profile
        # validates against the stored row.
        if self.cgpa is not None and self.cgpa_scale is not None and self.cgpa > self.cgpa_scale:
            raise ValueError(f"cgpa {self.cgpa:g} is higher than its scale {self.cgpa_scale:g}")
        return self


class PreferenceIn(BaseModel):
    """Partial update, same rule as :class:`ProfileIn`.

    ``preferred_countries`` and ``needs_funding`` keep their earlier values
    unless the request body actually mentions them.
    """

    # Every default is None. The old defaults ("Masters", "EUR", ...) were harmless only while
    # every caller remembered `exclude_unset=True`; one plain `.model_dump()` would have silently
    # reset a student's saved choices. The database supplies the real defaults for new rows.
    # (`None` for currency / countries / needs_funding is ignored by the service, never stored.)
    desired_degree: str | None = Field(default=None, max_length=60)
    desired_field: str | None = Field(default=None, max_length=160)
    preferred_countries: list[str] | None = Field(default=None, max_length=30)
    preferred_intake: str | None = Field(default=None, max_length=40)
    program_duration_years: float | None = Field(default=None, gt=0, le=10)
    study_mode: str | None = Field(default=None, max_length=40)
    tuition_budget_annual: float | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    living_budget_annual: float | None = Field(default=None, ge=0)
    scholarship_preference: str | None = Field(default=None, max_length=40)
    needs_funding: bool | None = None

    _trim_text = field_validator("desired_degree", "desired_field", "preferred_intake",
                                 "study_mode", "currency", mode="before")(_strip)

    @field_validator("preferred_countries")
    @classmethod
    def _clean_countries(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned = [c.strip() for c in v if isinstance(c, str) and c.strip()]
        if any(len(c) > 80 for c in cleaned):
            raise ValueError("country name too long")
        return cleaned


class ProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    # denormalised from the owning account so the profile page can show a
    # header without a second round-trip
    full_name: str | None = None
    email: str | None = None
    degree: str | None = None
    major: str | None = None
    university_name: str | None = None
    cgpa: float | None = None
    cgpa_scale: float = 4.0
    graduation_year: int | None = None
    specialization: str | None = None
    ielts: float | None = None
    toefl: int | None = None
    other_language_test: str | None = None
    gre: int | None = None
    gmat: int | None = None
    work_experience_years: float | None = None
    research_experience: str | None = None
    custom_instructions: str | None = None


class PreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    desired_degree: str | None = None
    desired_field: str | None = None
    preferred_countries: list[str] = Field(default_factory=list)
    preferred_intake: str | None = None
    program_duration_years: float | None = None
    study_mode: str | None = None
    tuition_budget_annual: float | None = None
    currency: str = "EUR"
    living_budget_annual: float | None = None
    scholarship_preference: str = "Any available funding"
    needs_funding: bool = False


class ProfileBundle(BaseModel):
    profile: ProfileOut | None = None
    preferences: PreferenceOut | None = None
    completion: dict[str, Any] = Field(default_factory=dict)


class CompletionOut(BaseModel):
    percent: int
    missing: list[str]
    sections: dict[str, int]
    section_titles: dict[str, str] = Field(default_factory=dict)
    mandatory_complete: bool = False


# --------------------------------------------------------------------------- search
class SearchRequest(BaseModel):
    custom_instructions: str | None = Field(default=None, max_length=2000)
    override_countries: list[str] | None = Field(default=None, max_length=30)
    override_budget: float | None = Field(default=None, ge=0)
    override_currency: str | None = Field(default=None, max_length=8)
    override_field: str | None = Field(default=None, max_length=160)
    override_degree: str | None = Field(default=None, max_length=60)
    include_not_eligible: bool = False
    limit: int = Field(default=12, ge=1, le=50)
    use_llm: bool | None = None


class CheckOut(BaseModel):
    kind: str
    label: str
    required: bool = True
    status: Literal["pass", "fail", "unknown", "not_required"]
    student_value: str | None = None
    required_value: str | None = None
    detail: str | None = None


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    run_id: str
    program_id: str
    eligibility: str
    bucket: str
    score: float
    score_breakdown: dict[str, Any] = Field(default_factory=dict)
    checks: list[dict[str, Any]] = Field(default_factory=list)
    reasons: list[str] = Field(default_factory=list)
    missing_info: list[str] = Field(default_factory=list)
    estimated_annual_cost: float | None = None
    cost_currency: str | None = None
    scholarship_matches: list[dict[str, Any]] = Field(default_factory=list)
    explanation_source: str = "template"
    requirement_snapshot: dict[str, Any] = Field(default_factory=dict)


class ProgramOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    university_id: str
    # denormalised university fields (used by the UI, fill rate 100%)
    university_name: str | None = None
    country: str | None = None
    city: str | None = None
    website: str | None = None
    is_public: bool | None = None
    ranking_note: str | None = None
    name: str
    degree_level: str
    field: str
    duration_years: float | None = None
    study_mode: str | None = None
    language_of_instruction: str | None = None
    annual_tuition: float | None = None
    currency: str = "EUR"
    application_deadline: str | None = None
    intakes: list[str] = Field(default_factory=list)
    application_fee: float | None = None
    application_portal: str | None = None
    official_program_url: str | None = None
    official_requirements_url: str | None = None
    # Defaults say "we don't know", never "official / verified": a record that reaches the UI
    # without these fields must not be presented as checked.
    source_type: str = "unknown"
    last_verified: str | None = None
    data_quality: str = "unverified"
    verification_note: str | None = None


class UniversityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    country: str
    city: str | None = None
    website: str | None = None
    is_public: bool | None = None
    ranking_note: str | None = None


class ProgramDetailOut(BaseModel):
    program: ProgramOut
    university: UniversityOut
    requirements: list[dict[str, Any]] = Field(default_factory=list)
    scholarships: list[dict[str, Any]] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class RecommendationCardOut(BaseModel):
    """Joined view for the UI: recommendation + program + university."""

    recommendation: RecommendationOut
    program: ProgramOut
    university: UniversityOut
    requirements: list[dict[str, Any]] = Field(default_factory=list)
    scholarships: list[dict[str, Any]] = Field(default_factory=list)


class SearchResponse(BaseModel):
    run_id: str
    duration_ms: int
    intent: dict[str, Any] = Field(default_factory=dict)
    trace: list[dict[str, Any]] = Field(default_factory=list)
    candidates_considered: int = 0
    recommendations: list[RecommendationCardOut] = Field(default_factory=list)
    counts: dict[str, int] = Field(default_factory=dict)
    llm_used: bool = False
    notes: list[str] = Field(default_factory=list)


# --------------------------------------------------------------------------- applications
class ApplicationCreate(BaseModel):
    program_id: str = Field(min_length=1, max_length=64)
    intake: str | None = Field(default=None, max_length=40)


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    application_id: str
    title: str
    description: str | None = None
    category: str = "general"
    due_date: str | None = None
    offset_days_before_deadline: int | None = None
    status: str = "todo"
    order_index: int = 0


class ChecklistItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    application_id: str
    doc_type: str
    label: str
    required: bool = True
    status: str = "missing"
    note: str | None = None
    document_id: str | None = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    program_id: str
    status: str
    deadline: str | None = None
    intake: str | None = None
    plan_generated_at: datetime | None = None
    submitted_at: datetime | None = None
    notes: str | None = None


class ApplicationDetailOut(BaseModel):
    application: ApplicationOut
    program: ProgramOut
    university: UniversityOut
    tasks: list[TaskOut] = Field(default_factory=list)
    checklist: list[ChecklistItemOut] = Field(default_factory=list)
    documents: list["DocumentOut"] = Field(default_factory=list)
    readiness: dict[str, Any] = Field(default_factory=dict)
    next_steps: list[str] = Field(default_factory=list)


class ApplicationStatusIn(BaseModel):
    status: ApplicationStatus
    notes: str | None = Field(default=None, max_length=2000)


class TaskUpdateIn(BaseModel):
    status: Literal["todo", "in_progress", "done"] | None = None
    due_date: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("due_date")
    @classmethod
    def _due_date_iso(cls, v: str | None) -> str | None:
        return _iso_date_or_none(_strip(v), name="due_date")


class ChecklistUpdateIn(BaseModel):
    status: Literal["missing", "uploaded", "needs_review", "not_applicable", "will_provide_later"]
    note: str | None = Field(default=None, max_length=1000)
    document_id: str | None = Field(default=None, max_length=64)


# --------------------------------------------------------------------------- documents
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    filename: str
    content_type: str | None = None
    size_bytes: int | None = None
    declared_type: str | None = None
    detected_type: str | None = None
    detection_confidence: float | None = None
    text_extractable: bool = False
    extracted_chars: int = 0
    extracted_facts: dict[str, Any] = Field(default_factory=dict)
    readability: str = "unknown"
    created_at: datetime


class GapAnalysisOut(BaseModel):
    application_id: str
    readiness_percent: int
    ready: int
    required_total: int
    items: list[dict[str, Any]] = Field(default_factory=list)
    attention: list[dict[str, Any]] = Field(default_factory=list)
    disclaimer: str = (
        "StudyPath checks file presence, readability and extracted content only. "
        "It does not verify authenticity of certificates."
    )


# --------------------------------------------------------------------------- SOP / CV
class SopGenerateIn(BaseModel):
    application_id: str | None = None
    program_id: str | None = None
    facts: dict[str, Any] = Field(default_factory=dict)
    # keys: motivation, projects[], achievements[], career_goal, why_program, why_country
    use_llm: bool | None = None


class SopDraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: str
    application_id: str | None = None
    title: str
    outline: list[dict[str, Any]] = Field(default_factory=list)
    content: str | None = None
    input_facts: dict[str, Any] = Field(default_factory=dict)
    generator: str = "template"
    approved: bool = False


class SopSaveIn(BaseModel):
    content: str = Field(max_length=30000)
    approved: bool = False


class CvReviewOut(BaseModel):
    score: int
    missing_sections: list[str] = Field(default_factory=list)
    present_sections: list[str] = Field(default_factory=list)
    suggestions: list[dict[str, Any]] = Field(default_factory=list)
    word_count: int = 0


# --------------------------------------------------------------------------- dashboard
class DashboardOut(BaseModel):
    user: UserOut
    completion: CompletionOut
    saved_count: int
    applications_by_status: dict[str, int] = Field(default_factory=dict)
    upcoming_deadlines: list[dict[str, Any]] = Field(default_factory=list)
    pending_tasks: list[dict[str, Any]] = Field(default_factory=list)
    latest_run: dict[str, Any] | None = None
    document_count: int = 0
    recent_activity: list[dict[str, Any]] = Field(default_factory=list)
    # chart-ready aggregates, all derived from this student's own rows
    stats: dict[str, Any] = Field(default_factory=dict)


# --------------------------------------------------------------------------- agent state
class StudyPathState(TypedDict, total=False):
    """Shared LangGraph state for Agent 1 (research -> recommendation)."""

    user_id: str
    student_profile: dict[str, Any]
    preferences: dict[str, Any]
    custom_instructions: str
    overrides: dict[str, Any]
    parsed_intent: dict[str, Any]
    candidate_programs: list[dict[str, Any]]
    program_bundles: dict[str, dict[str, Any]]
    requirement_sets: dict[str, list[dict[str, Any]]]
    eligibility_results: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    run_id: str
    trace: list[dict[str, Any]]
    notes: list[str]
    llm_used: bool
    limit: int


class ApplicationPlanState(TypedDict, total=False):
    """Shared LangGraph state for Agent 2 (application planning)."""

    user_id: str
    application_id: str
    program: dict[str, Any]
    student_profile: dict[str, Any]
    documents: list[dict[str, Any]]
    checklist: list[dict[str, Any]]
    readiness: dict[str, Any]
    tasks: list[dict[str, Any]]
    next_steps: list[str]
    trace: list[dict[str, Any]]


# Models that mention classes defined further down are finished here, once every name exists.
for _model in (UserOut, AccountOut, TokenOut, ApplicationDetailOut):
    _model.model_rebuild()