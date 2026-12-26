"""Student management service: accounts, profile, preferences, completion score."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import StudentPreference, StudentProfile, User
from app.services.security import hash_password, verify_password


class DataValidationError(ValueError):
    """A value is well-formed but not acceptable (e.g. CGPA above its own scale).

    Subclass of ValueError so existing `except ValueError` handlers still work, but
    routers should map it to HTTP 422, NOT to the "email already registered" 409.
    """


#: Weighted completion model -- sections add up to exactly 100.
#:
#: * A student needs ONE English test (IELTS *or* TOEFL *or* an "other / not taken yet"
#:   answer), not all of them. `english_test` is a computed field, see `completion()`.
#: * `research_experience` is deliberately NOT scored: many strong applicants have none,
#:   and an unreachable 100% only teaches students to ignore the bar.
#: * `currency` is not scored either: it always has a default, so it is never "missing".
_SECTIONS: dict[str, list[tuple[str, int]]] = {
    "academic": [("degree", 7), ("major", 8), ("cgpa", 12), ("graduation_year", 4),
                 ("university_name", 4)],
    "language": [("english_test", 11), ("work_experience_years", 4)],
    "preferences": [("desired_degree", 6), ("desired_field", 8), ("preferred_countries", 10),
                    ("preferred_intake", 6)],
    "financial": [("tuition_budget_annual", 9), ("scholarship_preference", 5),
                  ("living_budget_annual", 6)],
}
assert sum(w for fields in _SECTIONS.values() for _, w in fields) == 100

#: For these fields 0 is a real answer ("no experience", "free programmes only"),
#: so 0 must count as filled in.
_ZERO_IS_ANSWER = {"work_experience_years", "tuition_budget_annual", "living_budget_annual"}

_SECTION_TITLES = {
    "academic": "Academic background",
    "language": "Language & qualifications",
    "preferences": "Study preferences",
    "financial": "Financial information",
}
_MISSING_LABELS = {"english_test": "English test (or 'not taken yet')"}


# --------------------------------------------------------------------------- helpers
def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


_COUNTRY_ALIASES = {
    "usa": "United States", "us": "United States", "u.s.": "United States", "u.s.a.": "United States",
    "america": "United States", "united states of america": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "britain": "United Kingdom",
    "great britain": "United Kingdom", "england": "United Kingdom",
    "holland": "Netherlands", "the netherlands": "Netherlands", "deutschland": "Germany",
    "uae": "United Arab Emirates", "turkiye": "Turkey", "türkiye": "Turkey",
}


def normalize_country(name: str) -> str | None:
    """'germany ' -> 'Germany', 'UK' -> 'United Kingdom'. Keeps program search matching exact."""
    clean = " ".join((name or "").split())
    if not clean:
        return None
    alias = _COUNTRY_ALIASES.get(clean.lower())
    if alias:
        return alias
    return clean if clean != clean.lower() and clean != clean.upper() else clean.title()


def normalize_countries(values: list[str] | None) -> list[str]:
    out: list[str] = []
    for v in values or []:
        c = normalize_country(v)
        if c and c not in out:
            out.append(c)
    return out


# --------------------------------------------------------------------------- accounts
def get_user_by_email(db: Session, email: str) -> User | None:
    return db.execute(select(User).where(User.email == email.lower().strip())).scalars().first()


def get_user(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def register_user(db: Session, full_name: str, email: str, password: str) -> User:
    name = full_name.strip()
    if len(name) < 2:
        raise DataValidationError("invalid_name")
    if get_user_by_email(db, email):
        raise ValueError("email_already_registered")
    user = User(full_name=name, email=email.lower().strip(), password_hash=hash_password(password))
    db.add(user)
    try:
        db.flush()
        # create empty rows so every student has a profile + preferences immediately
        db.add(StudentProfile(user_id=user.id, cgpa_scale=4.0))
        db.add(StudentPreference(user_id=user.id))
        db.commit()
    except IntegrityError:
        # two sign-ups for the same email raced past the check above; the unique index won
        db.rollback()
        raise ValueError("email_already_registered") from None
    db.refresh(user)
    return user


_dummy_hash: str | None = None


def _dummy() -> str:
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = hash_password("studypath-timing-equaliser")
    return _dummy_hash


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None:
        # Do the same amount of hashing work, so response time does not reveal
        # whether an email address has an account.
        verify_password(password, _dummy())
        return None
    if not verify_password(password, user.password_hash):
        return None
    return user


ACCOUNT_FIELDS = ("phone", "country", "date_of_birth", "preferred_language")


def update_account(db: Session, user: User, data: dict[str, Any]) -> User:
    """Edit the account itself. Raises ValueError on a taken email.

    Partial update: keys absent from ``data`` keep their stored value; an
    explicit ``None`` clears an optional field.
    """
    if "full_name" in data and data["full_name"] is not None and data["full_name"].strip():
        user.full_name = data["full_name"].strip()
    if "email" in data and data["email"] is not None:
        email = data["email"].lower().strip()
        if email != user.email:
            taken = get_user_by_email(db, email)
            if taken is not None and taken.id != user.id:
                raise ValueError("email_already_registered")
            user.email = email
    for key in ACCOUNT_FIELDS:
        if key in data:
            value = data[key]
            if isinstance(value, str):
                value = value.strip() or None
            if key == "preferred_language" and not value:
                continue                      # never blank a NOT NULL column
            setattr(user, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ValueError("email_already_registered") from None
    db.refresh(user)
    return user


def build_account(db: Session, user: User) -> dict[str, Any]:
    """The whole saved picture of one student in a single payload.

    Returned by login / register / `PATCH /api/auth/me` / `GET /api/auth/me` so
    every screen can show what is already stored without another request.
    """
    profile = get_profile_row(db, user.id)
    prefs = get_preference_row(db, user.id)
    return {
        "user": user,
        "profile": profile,
        "preferences": prefs,
        "completion": completion(db, user.id, profile_row=profile, pref_row=prefs),
    }


def change_password(db: Session, user: User, current_password: str, new_password: str) -> bool:
    """Rotate the password after verifying the current one. False if it is wrong.

    Stamps `password_changed_at` (if the column exists) so the auth dependency can
    reject JWTs issued before the change -- see the note in the hand-over message.
    """
    if not verify_password(current_password, user.password_hash):
        return False
    if current_password == new_password:
        raise DataValidationError("new_password_must_differ")
    user.password_hash = hash_password(new_password)
    if hasattr(user, "password_changed_at"):
        user.password_changed_at = _utcnow()
    db.commit()
    db.refresh(user)
    return True


# --------------------------------------------------------------------------- profile
def get_profile_row(db: Session, user_id: str) -> StudentProfile:
    row = db.execute(select(StudentProfile).where(StudentProfile.user_id == user_id)).scalars().first()
    if row is None:
        row = StudentProfile(user_id=user_id, cgpa_scale=4.0)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def get_preference_row(db: Session, user_id: str) -> StudentPreference:
    row = db.execute(
        select(StudentPreference).where(StudentPreference.user_id == user_id)
    ).scalars().first()
    if row is None:
        row = StudentPreference(user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


PROFILE_FIELDS = {
    "degree", "major", "university_name", "cgpa", "cgpa_scale", "graduation_year",
    "specialization", "ielts", "toefl", "other_language_test", "gre", "gmat",
    "work_experience_years", "research_experience", "custom_instructions",
}
PREFERENCE_FIELDS = {
    "desired_degree", "desired_field", "preferred_countries", "preferred_intake",
    "program_duration_years", "study_mode", "tuition_budget_annual", "currency",
    "living_budget_annual", "scholarship_preference", "needs_funding",
}
#: Columns that must never be blanked: a request that sends null for them is ignored.
_NEVER_NULL = {"cgpa_scale", "currency", "needs_funding", "preferred_countries"}


def _check_profile(row: StudentProfile) -> None:
    """Validate the row AS IT WILL BE STORED -- this catches cross-field mistakes that
    a request schema cannot (e.g. only `cgpa` is sent, and the stored scale is 4.0)."""
    scale = row.cgpa_scale or 4.0
    if row.cgpa is not None and not 0 <= row.cgpa <= scale:
        raise DataValidationError(f"cgpa_out_of_range: {row.cgpa} is not between 0 and {scale:g}")
    if row.ielts is not None and not 0 <= row.ielts <= 9:
        raise DataValidationError("ielts_out_of_range")
    if row.toefl is not None and not 0 <= row.toefl <= 120:
        raise DataValidationError("toefl_out_of_range")
    if row.work_experience_years is not None and not 0 <= row.work_experience_years <= 60:
        raise DataValidationError("work_experience_out_of_range")
    if row.graduation_year is not None and not 1980 <= row.graduation_year <= 2040:
        raise DataValidationError("graduation_year_out_of_range")


def update_profile(db: Session, user_id: str, data: dict[str, Any]) -> StudentProfile:
    """Apply a *partial* update to the academic profile.

    Only the keys present in ``data`` are written, so saving one section of the
    profile page can never blank out a section that was saved earlier. To clear
    a field, pass it explicitly as ``None``. (Routers must build ``data`` with
    ``payload.model_dump(exclude_unset=True)``.)
    """
    row = get_profile_row(db, user_id)
    for key, value in data.items():
        if key not in PROFILE_FIELDS:
            continue
        if value is None and key in _NEVER_NULL:
            continue
        setattr(row, key, value)
    try:
        _check_profile(row)
    except DataValidationError:
        db.rollback()                       # discard the bad values still pending on the row
        raise
    db.commit()
    db.refresh(row)
    return row


def update_preferences(db: Session, user_id: str, data: dict[str, Any]) -> StudentPreference:
    """Apply a *partial* update to the study preferences, same rule as above.

    ``needs_funding=False`` is a real value and is kept; a key that is simply
    absent from ``data`` leaves the stored value alone.
    """
    for money in ("tuition_budget_annual", "living_budget_annual"):
        if data.get(money) is not None and data[money] < 0:
            raise DataValidationError(f"{money}_negative")
    row = get_preference_row(db, user_id)
    for key, value in data.items():
        if key not in PREFERENCE_FIELDS:
            continue
        if value is None and key in _NEVER_NULL:
            continue
        if key == "preferred_countries":
            value = normalize_countries(value)
        if key == "currency":
            value = value.upper()
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


def profile_to_dict(row: StudentProfile) -> dict[str, Any]:
    """The dict shape consumed by the domain engines and Agent 1."""
    return {
        "degree": row.degree,
        "major": row.major,
        "university_name": row.university_name,
        "cgpa": row.cgpa,
        "cgpa_scale": row.cgpa_scale or 4.0,
        "graduation_year": row.graduation_year,
        "specialization": row.specialization,
        "ielts": row.ielts,
        "toefl": row.toefl,
        "other_language_test": row.other_language_test,
        "gre": row.gre,
        "gmat": row.gmat,
        "work_experience_years": row.work_experience_years,
        "research_experience": row.research_experience,
        "custom_instructions": row.custom_instructions,
    }


def preferences_to_dict(row: StudentPreference) -> dict[str, Any]:
    return {
        "desired_degree": row.desired_degree,
        "desired_field": row.desired_field,
        "preferred_countries": row.preferred_countries or [],
        "preferred_intake": row.preferred_intake,
        "program_duration_years": row.program_duration_years,
        "study_mode": row.study_mode,
        "tuition_budget_annual": row.tuition_budget_annual,
        "currency": row.currency or "EUR",
        "living_budget_annual": row.living_budget_annual,
        "scholarship_preference": row.scholarship_preference,
        "needs_funding": bool(row.needs_funding),
    }


def _is_present(field: str, value: Any) -> bool:
    if value is None or value == "" or value == []:
        return False
    if field in _ZERO_IS_ANSWER:
        return True
    return value != 0


def completion(db: Session, user_id: str, profile_row: StudentProfile | None = None,
               pref_row: StudentPreference | None = None) -> dict[str, Any]:
    """Weighted profile-completion score with the missing fields listed."""
    profile = profile_to_dict(profile_row or get_profile_row(db, user_id))
    prefs = preferences_to_dict(pref_row or get_preference_row(db, user_id))
    merged = {**profile, **prefs}
    # ONE English test is enough. "Other test" / "Not taken yet" also counts as answered.
    merged["english_test"] = (merged.get("ielts") or merged.get("toefl")
                              or (merged.get("other_language_test") or "").strip() or None)

    sections: dict[str, int] = {}
    missing: list[str] = []
    total = 0

    for section, fields in _SECTIONS.items():
        got = 0
        possible = sum(weight for _, weight in fields)
        for field, weight in fields:
            if _is_present(field, merged.get(field)):
                got += weight
            else:
                missing.append(_MISSING_LABELS.get(field, field.replace("_", " ")))
        sections[section] = int(round(100 * got / possible)) if possible else 0
        total += got

    possible_total = sum(w for fields in _SECTIONS.values() for _, w in fields) or 1
    return {
        "percent": int(round(100 * total / possible_total)),
        "missing": missing,
        "sections": sections,
        "section_titles": {k: _SECTION_TITLES.get(k, k) for k in sections},
        "mandatory_complete": all(
            merged.get(f) not in (None, "", [])
            for f in ("degree", "major", "cgpa", "desired_degree", "desired_field")
        ),
    }


# --------------------------------------------------------------------------- deletion
def _delete_user_files(db: Session, user_id: str) -> int:
    """Remove the student's uploaded documents from disk (the DB rows go with the user).

    Deleting only the rows would leave transcripts / passports on the server forever.
    The path column name is looked up defensively -- adjust the tuple to match your model.
    """
    try:
        from app.db.models import Document
    except ImportError:
        return 0
    removed = 0
    for doc in db.execute(select(Document).where(Document.user_id == user_id)).scalars():
        for attr in ("stored_path", "storage_path", "file_path", "path"):
            location = getattr(doc, attr, None)
            if location:
                try:
                    Path(location).unlink(missing_ok=True)
                    removed += 1
                except OSError:
                    pass
                break
    return removed


def delete_user(db: Session, user_id: str) -> bool:
    user = db.get(User, user_id)
    if user is None:
        return False
    _delete_user_files(db, user_id)
    db.delete(user)
    db.commit()
    return True