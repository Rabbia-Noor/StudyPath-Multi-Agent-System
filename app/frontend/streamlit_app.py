"""StudyPath — Streamlit frontend.

Run:  streamlit run app/frontend/streamlit_app.py
Needs the FastAPI backend running (uvicorn app.main:app --port 8000).

The sidebar navigation is a custom HTML nav driven by query params, so the app
looks like a product rather than a default Streamlit script.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# --- import bootstrap -------------------------------------------------------
# This file is executed by `streamlit run`, which puts the script's own
# directory FIRST on sys.path. We must insert the project root at position 0
# *and* drop our own directory, otherwise a module in here could shadow a
# top-level package. (This file used to be called app.py, which made
# `import app` resolve to the file instead of the `app/` package.)
_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parents[1]
sys.path = [str(_ROOT)] + [p for p in sys.path if p not in (str(_HERE), str(_ROOT))]

# Streamlit re-executes this script in the *same* interpreter, so sys.modules
# survives between reruns. If a shadowed module (e.g. a bare `app.py` picked up
# by an earlier, mis-ordered import) is already cached, evict it and anything
# derived from it before importing the real package.
_shadowed = sys.modules.get("app")
if _shadowed is not None and not hasattr(_shadowed, "__path__"):
    for _name in [m for m in sys.modules
                  if m == "app" or m.startswith("app.")]:
        sys.modules.pop(_name, None)

import streamlit as st  # noqa: E402

from app.frontend import theme  # noqa: E402
from app.frontend.api_client import Api, ApiError  # noqa: E402

st.set_page_config(
    page_title="StudyPath — Study Abroad Planner",
    page_icon="◆",
    layout="wide",
    initial_sidebar_state="expanded",
)

theme.inject()

API_URL = os.environ.get("STUDYPATH_API_URL", "http://localhost:8000")

NAV_GROUPS: list[tuple[str, list[tuple[str, str, str]]]] = [
    ("Overview", [
        ("dashboard", "Dashboard", "⬢"),
    ]),
    ("Find programmes", [
        ("search", "Find Universities", "◎"),
        ("recommendations", "My Recommendations", "★"),
        ("saved", "Saved Universities", "❏"),
        ("compare", "Compare", "⇄"),
    ]),
    ("Apply", [
        ("applications", "My Applications", "▤"),
        ("planner", "Application Planner", "⏱"),
        ("documents", "Documents", "⎘"),
        ("sop", "SOP & CV Studio", "✎"),
    ]),
    ("Account", [
        ("profile", "My Profile", "◍"),
        ("settings", "Settings", "⚙"),
    ]),
]


# --------------------------------------------------------------------------- session
def api() -> Api:
    token = st.session_state.get("token")
    return Api(API_URL, token=token)


def current_page() -> str:
    page = st.query_params.get("page", "dashboard")
    if isinstance(page, list):
        page = page[0]
    return page


def go(page: str) -> None:
    st.query_params["page"] = page
    st.rerun()


def logout() -> None:
    st.session_state.pop("token", None)
    st.session_state.pop("user", None)
    st.query_params.clear()
    st.rerun()


# --------------------------------------------------------------------------- chrome
def render_sidebar() -> None:
    user = st.session_state.get("user") or {}
    page = current_page()
    initials = "".join(p[0] for p in (user.get("full_name") or "S").split()[:2]).upper()

    links: list[str] = []
    for group, items in NAV_GROUPS:
        links.append(f'<p class="sp-nav-group">{group}</p>')
        for key, label, icon in items:
            active = " active" if key == page else ""
            links.append(
                f'<a class="{active.strip()}" href="?page={key}" target="_self">'
                f'<span class="ico">{icon}</span>{label}</a>'
            )

    st.sidebar.markdown(
        '<div class="sp-brand"><div class="sp-brand-name">'
        '<span class="sp-brand-mark">◆</span> StudyPath</div>'
        '<div class="sp-brand-sub">Study abroad planner</div></div>'
        f'<nav class="sp-nav">{"".join(links)}</nav>',
        unsafe_allow_html=True,
    )

    st.sidebar.markdown(
        '<div class="sp-side-foot">'
        f'<b style="color:#cbd5e1">{initials}</b> · {user.get("full_name", "Student")}<br>'
        f'<span style="font-size:.7rem">{user.get("email", "")}</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Sign out", use_container_width=True):
        logout()


# --------------------------------------------------------------------------- auth screen
def render_auth() -> None:
    st.markdown(
        '<div class="sp-auth">'
        '<div class="sp-hero">'
        '<div class="sp-eyebrow" style="color:#a5b4fc">Agentic study-abroad planning</div>'
        '<h1>Find the right programme.<br>Then actually get in.</h1>'
        '<p>StudyPath combines your academic profile with a research agent that checks published '
        'requirements, costs and scholarships — then a planning agent that turns your shortlist '
        'into a deadline-driven application plan.</p>'
        '<div class="sp-hero-tags">'
        '<span>LangGraph agents</span><span>MCP tool layer</span><span>A2A protocol</span>'
        '<span>Deterministic eligibility</span></div>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown('<div class="sp-h2" style="margin-top:.2rem">Why students use StudyPath</div>',
                    unsafe_allow_html=True)
        for icon, title, body in [
            ("◎", "Research agent that cites sources",
             "Every recommendation links to the official programme page and shows when the data was verified."),
            ("⚖", "Eligibility you can audit",
             "CGPA, degree and English requirements are compared in code — not guessed by a language model."),
            ("⏱", "A plan, not just a list",
             "Pick a programme and get a document checklist, gap analysis and a backwards-planned timeline."),
            ("✎", "SOP and CV help, grounded in your facts",
             "Outlines are programme-specific. The assistant never invents experience you do not have."),
        ]:
            st.markdown(
                f'<div class="sp-feature"><div class="ic">{icon}</div>'
                f'<div><b>{title}</b><span>{body}</span></div></div>',
                unsafe_allow_html=True,
            )

    with right:
        tab_login, tab_register = st.tabs(["Sign in", "Create account"])
        with tab_login:
            with st.form("login_form"):
                email = st.text_input("Email", placeholder="you@example.com")
                password = st.text_input("Password", type="password", placeholder="••••••••")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if submitted:
                try:
                    result = api().login(email.strip(), password)
                    st.session_state["token"] = result["access_token"]
                    st.session_state["user"] = result["user"]
                    go("dashboard")
                except ApiError as exc:
                    st.error(exc.message)

        with tab_register:
            with st.form("register_form"):
                full_name = st.text_input("Full name", placeholder="Ayesha Khan")
                email_r = st.text_input("Email", placeholder="you@example.com", key="reg_email")
                password_r = st.text_input("Password (min 6 characters)", type="password",
                                           placeholder="••••••••", key="reg_pw")
                submitted_r = st.form_submit_button("Create account", type="primary",
                                                    use_container_width=True)
            if submitted_r:
                if len(password_r) < 6:
                    st.error("Password must be at least 6 characters.")
                elif not full_name.strip() or "@" not in email_r:
                    st.error("Please enter your full name and a valid email address.")
                else:
                    try:
                        result = api().register(full_name.strip(), email_r.strip(), password_r)
                        st.session_state["token"] = result["access_token"]
                        st.session_state["user"] = result["user"]
                        go("profile")
                    except ApiError as exc:
                        st.error(exc.message)

        st.markdown(
            '<p class="sp-muted" style="margin-top:1rem">Your profile is stored in the StudyPath '
            'database and is only visible to you. Programme data is a prototype catalog — always '
            'confirm details on the official page.</p>',
            unsafe_allow_html=True,
        )


# --------------------------------------------------------------------------- router
def render_page(page: str) -> None:
    from app.frontend.views import (
        applications_view,
        compare_view,
        dashboard_view,
        documents_view,
        planner_view,
        profile_view,
        recommendations_view,
        saved_view,
        search_view,
        settings_view,
        sop_view,
    )

    routes = {
        "dashboard": dashboard_view.render,
        "search": search_view.render,
        "recommendations": recommendations_view.render,
        "saved": saved_view.render,
        "compare": compare_view.render,
        "applications": applications_view.render,
        "planner": planner_view.render,
        "documents": documents_view.render,
        "sop": sop_view.render,
        "profile": profile_view.render,
        "settings": settings_view.render,
    }
    renderer = routes.get(page, dashboard_view.render)
    try:
        renderer(api())
    except ApiError as exc:
        st.error(f"Something went wrong: {exc.message}")
        if exc.status == 401:
            logout()


def main() -> None:
    if not st.session_state.get("token"):
        render_auth()
        return

    if "user" not in st.session_state:
        try:
            st.session_state["user"] = api().me()
        except ApiError:
            logout()
            return

    render_sidebar()
    render_page(current_page())


main()
