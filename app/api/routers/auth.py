"""Auth + student profile / preferences endpoints (Module 1)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.base import get_db
from app.db.models import User
from app.schemas import (
    AccountOut,
    AccountUpdateIn,
    CompletionOut,
    LoginIn,
    PasswordChangeIn,
    PreferenceIn,
    PreferenceOut,
    ProfileBundle,
    ProfileIn,
    ProfileOut,
    RegisterIn,
    TokenOut,
    UserOut,
)
from app.services import users as users_svc
from app.services.security import create_access_token
from app.services.users import DataValidationError

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    try:
        user = users_svc.register_user(db, payload.full_name, payload.email, payload.password)
    except DataValidationError as exc:          # must come BEFORE ValueError (it is a subclass)
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, "Email is already registered") from exc
    token = create_access_token(user.id, user.email, user.role)
    return TokenOut(access_token=token, user=UserOut.model_validate(user),
                    account=_account(db, user))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    """Sign in and return everything already saved for this student.

    The `account` block (profile, preferences, completion) is filled from the
    database, so a fresh browser session on any device shows exactly the same
    details as the one where they were entered.
    """
    user = users_svc.authenticate(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(401, "Incorrect email or password")
    token = create_access_token(user.id, user.email, user.role)
    return TokenOut(access_token=token, user=UserOut.model_validate(user),
                    account=_account(db, user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> UserOut:
    """Just the account row (id, name, email, role, contact details)."""
    return UserOut.model_validate(user)


@router.get("/account", response_model=AccountOut)
def get_account(user: User = Depends(current_user),
                db: Session = Depends(get_db)) -> AccountOut:
    """The signed-in student's saved account + profile + preferences + completion.

    `/me` stays the minimal identity endpoint; this is the full picture every
    page can rely on after a page refresh or on a second device.
    """
    return _account(db, user)


@router.patch("/me", response_model=TokenOut)
def update_me(payload: AccountUpdateIn, user: User = Depends(current_user),
              db: Session = Depends(get_db)) -> TokenOut:
    """Edit the account. A fresh token is returned because the email is a claim.

    `exclude_none` is deliberately NOT used: sending ``{"phone": null}`` must
    clear the phone number, while a key that is absent stays untouched.
    """
    try:
        updated = users_svc.update_account(db, user, payload.model_dump(exclude_unset=True))
    except DataValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, "Email is already registered") from exc
    token = create_access_token(updated.id, updated.email, updated.role)
    return TokenOut(access_token=token, user=UserOut.model_validate(updated),
                    account=_account(db, updated))


@router.post("/password", status_code=204)
def change_password(payload: PasswordChangeIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> None:
    # Length, blank and "must differ" rules live in PasswordChangeIn. The password is used
    # exactly as typed -- never strip it, or the stored value stops matching what they enter.
    try:
        changed = users_svc.change_password(db, user, payload.current_password,
                                            payload.new_password)
    except DataValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not changed:
        raise HTTPException(401, "Current password is incorrect")


# --------------------------------------------------------------------------- profile
profile_router = APIRouter(prefix="/api/profile", tags=["profile"])


def _account(db: Session, user: User) -> AccountOut:
    """Assemble the login/me bundle from the database."""
    data = users_svc.build_account(db, user)
    profile = ProfileOut.model_validate(data["profile"])
    profile.full_name = user.full_name
    profile.email = user.email
    return AccountOut(
        user=UserOut.model_validate(data["user"]),
        profile=profile,
        preferences=PreferenceOut.model_validate(data["preferences"]),
        completion=CompletionOut(
            percent=data["completion"]["percent"],
            missing=data["completion"]["missing"],
            sections=data["completion"]["sections"],
            section_titles=data["completion"]["section_titles"],
            mandatory_complete=data["completion"]["mandatory_complete"],
        ),
    )


def _bundle(db: Session, user: User) -> ProfileBundle:
    profile = users_svc.get_profile_row(db, user.id)
    prefs = users_svc.get_preference_row(db, user.id)
    out = ProfileOut.model_validate(profile)
    out.full_name = user.full_name
    out.email = user.email
    return ProfileBundle(
        profile=out,
        preferences=PreferenceOut.model_validate(prefs),
        completion=users_svc.completion(db, user.id),
    )


@profile_router.get("", response_model=ProfileBundle)
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)) -> ProfileBundle:
    return _bundle(db, user)


@profile_router.put("", response_model=ProfileBundle)
def put_profile(payload: ProfileIn, user: User = Depends(current_user),
                db: Session = Depends(get_db)) -> ProfileBundle:
    # exclude_unset is important: the UI saves one tab at a time and a field
    # that is absent from the body must keep its stored value (see ProfileIn).
    try:
        users_svc.update_profile(db, user.id, payload.model_dump(exclude_unset=True))
    except DataValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _bundle(db, user)


@profile_router.put("/preferences", response_model=ProfileBundle)
def put_preferences(payload: PreferenceIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> ProfileBundle:
    # `needs_funding=False` is a real boolean, so only *unset* keys are dropped.
    try:
        users_svc.update_preferences(db, user.id, payload.model_dump(exclude_unset=True))
    except DataValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _bundle(db, user)


@profile_router.get("/completion", response_model=CompletionOut)
def get_completion(user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> CompletionOut:
    data = users_svc.completion(db, user.id)
    return CompletionOut(percent=data["percent"], missing=data["missing"],
                         sections=data["sections"],
                         section_titles=data["section_titles"],
                         mandatory_complete=data["mandatory_complete"])