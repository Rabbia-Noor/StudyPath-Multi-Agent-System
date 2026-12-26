"""Session-level access to the signed-in student's saved account.

One place that answers "who is signed in and what do we already know about
them", so every page reads the same data instead of re-deriving it.

What lives where
----------------
* ``st.session_state["token"]``   — the JWT for this browser session.
* ``st.session_state["account"]`` — the server's `AccountOut` bundle:
  ``{user, profile, preferences, completion}``.
* ``st.session_state["user"]``    — kept as a mirror of ``account["user"]`` for
  older code paths.
* browser cookie ``studypath_token`` — a copy of the JWT so the login survives
  a page refresh (``st.session_state`` is wiped on every refresh).

Source of truth is the database: login/register return the bundle, and
:func:`refresh` re-reads it from ``GET /api/auth/account`` at the top of every
page render. That is what makes the details consistent across pages and across
sessions — nothing is only kept in `session_state`.

Surviving a refresh
-------------------
Login saves the token in a cookie (:func:`adopt_login`). On the next page load
:func:`restore_from_cookie` reads it back, and the API call validates it. An
expired or invalid token is discarded and the student sees the login page.
"""
from __future__ import annotations

from typing import Any, Callable

import streamlit as st

from app.frontend.api_client import Api, ApiError

_ACCOUNT_KEY = "account"
_USER_KEY = "user"

_COOKIE = "studypath_token"
_COOKIE_MAX_AGE = 60 * 60 * 24 * 7   # seconds; keep this <= your JWT lifetime

def _run_js(js: str) -> None:
    try:
        st.iframe(f"<script>{js}</script>", height=1)
    except Exception:
        pass


def _save_cookie(tok: str) -> None:
    _run_js(f"window.parent.document.cookie="
            f"'{_COOKIE}={tok}; max-age={_COOKIE_MAX_AGE}; path=/; SameSite=Lax';")


def _drop_cookie() -> None:
    _run_js(f"window.parent.document.cookie="
            f"'{_COOKIE}=; max-age=0; path=/; SameSite=Lax';")


# --------------------------------------------------------------------------- session state
def token() -> str | None:
    value = st.session_state.get("token")
    return value if isinstance(value, str) and value else None


def is_signed_in() -> bool:
    return token() is not None


def _store(account: dict[str, Any]) -> dict[str, Any]:
    """Write the bundle into session state and keep the `user` mirror in sync."""
    st.session_state[_ACCOUNT_KEY] = account
    if isinstance(account.get("user"), dict):
        st.session_state[_USER_KEY] = account["user"]
    return account


def adopt_login(result: dict[str, Any]) -> dict[str, Any]:
    """Store what login/register returned (token + account bundle).

    Login and register already carry the account bundle, so `refresh` is only
    needed when it is missing. The token is also saved in a browser cookie so
    the student stays signed in after a page refresh.
    """
    st.session_state["token"] = result["access_token"]
    _save_cookie(result["access_token"])
    account = result.get("account")
    if isinstance(account, dict) and account.get("user"):
        return _store(account)
    # fall back to the user row alone; `refresh` will fill the rest
    user = result.get("user") or {}
    st.session_state[_USER_KEY] = user
    st.session_state[_ACCOUNT_KEY] = {"user": user, "profile": None,
                                      "preferences": None, "completion": None}
    return st.session_state[_ACCOUNT_KEY]


def clear() -> None:
    """Sign out: forget the token everywhere, including the browser cookie."""
    st.session_state.pop("token", None)
    st.session_state.pop(_ACCOUNT_KEY, None)
    st.session_state.pop(_USER_KEY, None)
    _drop_cookie()


def restore_from_cookie(make_api: Callable[[], Api]) -> bool:
    """If the browser still holds a valid token, sign the student back in.

    Call once per run from `streamlit_app.main`, before deciding whether to show
    the login page. `make_api` builds the API client; it is called AFTER the
    token is placed in session state so the request carries it.
    """
    if is_signed_in():
        return True
    saved = st.context.cookies.get(_COOKIE)      # sent by the browser with the page request
    if not saved or not isinstance(saved, str):
        return False
    st.session_state["token"] = saved
    err = safe_refresh(make_api())               # GET /api/auth/account validates the JWT
    if err is not None:                          # expired / invalid / rejected
        st.session_state.pop("token", None)
        st.session_state.pop(_ACCOUNT_KEY, None)
        st.session_state.pop(_USER_KEY, None)
        _drop_cookie()
        return False
    return True


# --------------------------------------------------------------------------- reads
def account() -> dict[str, Any]:
    """The cached account bundle (never fetched here).

    Shape: ``{"user": {...}, "profile": {...}, "preferences": {...},
    "completion": {...}}``. Missing pieces are `None`.
    """
    value = st.session_state.get(_ACCOUNT_KEY)
    if isinstance(value, dict):
        return value
    user = st.session_state.get(_USER_KEY)
    if isinstance(user, dict):
        return {"user": user, "profile": None, "preferences": None, "completion": None}
    return {"user": {}, "profile": None, "preferences": None, "completion": None}


def user() -> dict[str, Any]:
    """The signed-in student's account row (name, email, contact details)."""
    return account().get("user") or {}


def profile() -> dict[str, Any]:
    """Academic profile as saved in the database."""
    return account().get("profile") or {}


def preferences() -> dict[str, Any]:
    """Study + financial preferences as saved in the database."""
    return account().get("preferences") or {}


def completion() -> dict[str, Any]:
    """Completion score / missing fields, as computed by the API."""
    return account().get("completion") or {}


def display_name() -> str:
    return (user().get("full_name") or "").strip() or "Student"


def initials() -> str:
    parts = display_name().split()
    return "".join(p[0] for p in parts[:2]).upper() or "S"


# --------------------------------------------------------------------------- writes
def refresh(api: Api) -> dict[str, Any]:
    """Re-read the saved account from the database. Raises ApiError on failure.

    Called once per page render from `streamlit_app.main`, so every page starts
    from the same server-side state even if a form in another tab changed it.
    """
    data = api.account()
    if isinstance(data, dict) and data.get("user"):
        return _store(data)
    return account()


def apply_login_result(result: dict[str, Any]) -> dict[str, Any]:
    """After PATCH /auth/me or a profile write, adopt the fresh server state."""
    if result.get("access_token"):
        st.session_state["token"] = result["access_token"]
        _save_cookie(result["access_token"])   # keep the cookie in step with a renewed token
    account_block = result.get("account")
    if isinstance(account_block, dict) and account_block.get("user"):
        return _store(account_block)
    if isinstance(result.get("user"), dict):
        current = dict(account())
        current["user"] = result["user"]
        return _store(current)
    return account()


def apply_profile_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Adopt the response of PUT /api/profile or /api/profile/preferences."""
    current = dict(account())
    if isinstance(bundle.get("profile"), dict):
        current["profile"] = bundle["profile"]
    if isinstance(bundle.get("preferences"), dict):
        current["preferences"] = bundle["preferences"]
    if isinstance(bundle.get("completion"), dict):
        current["completion"] = bundle["completion"]
    # the profile row carries the account header it was denormalised from
    profile = current.get("profile") or {}
    if profile.get("full_name") or profile.get("email"):
        user_row = dict(current.get("user") or {})
        if profile.get("full_name"):
            user_row["full_name"] = profile["full_name"]
        if profile.get("email"):
            user_row["email"] = profile["email"]
        current["user"] = user_row
    return _store(current)


def safe_refresh(api: Api) -> ApiError | None:
    """`refresh` that never raises; returns the ApiError instead (None on success)."""
    try:
        refresh(api)
        return None
    except ApiError as exc:
        return exc