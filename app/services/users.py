"""Student management service: accounts, profile, preferences, completion score."""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import StudentPreference, StudentProfile, User
from app.services.security import hash_password, verify_password

#: Weighted completion model — sections add up to 100.
_SECTIONS: dict[str, list[tuple[str, int]]] = {
    "academic": [("degree", 7), ("major", 7), ("cgpa", 9), ("graduation_year", 5),
                 ("university_name", 4)],
    "language": [("ielts", 8), ("toefl", 5), ("work_experience_years", 5),
                 ("research_experience", 4)],
    "preferences": [("desired_degree", 6), ("desired_field", 6), ("preferred_countries", 7),
                    ("preferred_intake", 4)],
    "financial": [("tuition_budget_annual", 8), ("currency", 3),
                  ("scholarship_preference", 6), ("living_budget_annual", 6)],
}
_SECTION_TITLES = {
    "academic": "Academic background",
    "language": "Language & qualifications",
    "preferences": "Study preferences",
    "financial": "Financial information",
}


# --------------------------------------------------------------------------- accounts
def get_user_by_email(db: Session, email: str) -> User | None:
    return db.execute(select(User).where(User.email == email.lower().strip())).scalars().first()


def get_user(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def register_user(db: Session, full_name: str, email: str, password: str) -> User:
    if get_user_by_email(db, email):
        raise ValueError("email_already_registered")
    user = User(full_name=full_name.strip(), email=email.lower().strip(),
                password_hash=hash_password(password))
    db.add(user)
    db.flush()
    # create empty rows so every student has a profile + preferences immediately
    db.add(StudentProfile(user_id=user.id, cgpa_scale=4.0))
    db.add(StudentPreference(user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None or not verify_password(password, user.password_hash):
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
    db.commit()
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
        "completion": completion(db, user.id),
    }


def change_password(db: Session, user: User, current_password: str, new_password: str) -> bool:
    """Rotate the password after verifying the current one. False if it is wrong."""
    if not verify_password(current_password, user.password_hash):
        return False
    user.password_hash = hash_password(new_password)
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


def update_profile(db: Session, user_id: str, data: dict[str, Any]) -> StudentProfile:
    """Apply a *partial* update to the academic profile.

    Only the keys present in ``data`` are written, so saving one section of the
    profile page can never blank out a section that was saved earlier. To clear
    a field, pass it explicitly as ``None``.
    """
    row = get_profile_row(db, user_id)
    for key, value in data.items():
        if key in PROFILE_FIELDS:
            setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return row


def update_preferences(db: Session, user_id: str, data: dict[str, Any]) -> StudentPreference:
    """Apply a *partial* update to the study preferences, same rule as above.

    ``needs_funding=False`` is a real value and is kept; a key that is simply
    absent from ``data`` leaves the stored value alone.
    """
    row = get_preference_row(db, user_id)
    for key, value in data.items():
        if key in PREFERENCE_FIELDS:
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


def completion(db: Session, user_id: str) -> dict[str, Any]:
    """Weighted profile-completion score with the missing fields listed."""
    profile = profile_to_dict(get_profile_row(db, user_id))
    prefs = preferences_to_dict(get_preference_row(db, user_id))
    merged = {**profile, **prefs}

    sections: dict[str, int] = {}
    missing: list[str] = []
    total = 0

    for section, fields in _SECTIONS.items():
        got = 0
        possible = sum(weight for _, weight in fields)
        for field, weight in fields:
            value = merged.get(field)
            present = value not in (None, "", [], 0) if field != "work_experience_years" else value is not None
            if present:
                got += weight
            else:
                missing.append(field.replace("_", " "))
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


def delete_user(db: Session, user_id: str) -> bool:
    user = db.get(User, user_id)
    if user is None:
        return False
    db.delete(user)
    db.commit()
    return True
