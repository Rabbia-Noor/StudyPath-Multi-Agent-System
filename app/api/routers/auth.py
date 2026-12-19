"""Auth + student profile / preferences endpoints (Module 1)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.db.base import get_db
from app.db.models import User
from app.schemas import (
    CompletionOut,
    LoginIn,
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

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(payload: RegisterIn, db: Session = Depends(get_db)) -> TokenOut:
    try:
        user = users_svc.register_user(db, payload.full_name, payload.email, payload.password)
    except ValueError as exc:
        raise HTTPException(409, "Email is already registered") from exc
    token = create_access_token(user.id, user.email, user.role)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = users_svc.authenticate(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(401, "Incorrect email or password")
    token = create_access_token(user.id, user.email, user.role)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)) -> UserOut:
    return UserOut.model_validate(user)


# --------------------------------------------------------------------------- profile
profile_router = APIRouter(prefix="/api/profile", tags=["profile"])


@profile_router.get("", response_model=ProfileBundle)
def get_profile(user: User = Depends(current_user), db: Session = Depends(get_db)) -> ProfileBundle:
    profile = users_svc.get_profile_row(db, user.id)
    prefs = users_svc.get_preference_row(db, user.id)
    return ProfileBundle(
        profile=ProfileOut.model_validate(profile),
        preferences=PreferenceOut.model_validate(prefs),
        completion=users_svc.completion(db, user.id),
    )


@profile_router.put("", response_model=ProfileBundle)
def put_profile(payload: ProfileIn, user: User = Depends(current_user),
                db: Session = Depends(get_db)) -> ProfileBundle:
    users_svc.update_profile(db, user.id, payload.model_dump())
    return get_profile(user, db)


@profile_router.put("/preferences", response_model=ProfileBundle)
def put_preferences(payload: PreferenceIn, user: User = Depends(current_user),
                    db: Session = Depends(get_db)) -> ProfileBundle:
    data = payload.model_dump()
    # `needs_funding` is a real boolean, keep it even when False
    users_svc.update_preferences(db, user.id, data)
    return get_profile(user, db)


@profile_router.get("/completion", response_model=CompletionOut)
def get_completion(user: User = Depends(current_user),
                   db: Session = Depends(get_db)) -> CompletionOut:
    data = users_svc.completion(db, user.id)
    return CompletionOut(percent=data["percent"], missing=data["missing"],
                         sections=data["sections"])
