"""StudyPath — Streamlit frontend.

Run:  streamlit run app/frontend/streamlit_app.py
Needs the FastAPI backend running (uvicorn app.main:app --port 8000).

Signed-out visitors see a public landing page (what StudyPath is, how it works,
what it will ask you for) with sign-in / create-account in the corner. Signed-in
users get the app: sidebar navigation (a custom HTML nav driven by query params),
dashboard, matching, shortlist, planning and document tools.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
import time     
from app.frontend import session, theme  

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

NAV_GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    ("Overview", [
        ("dashboard", "Dashboard"),
    ]),
       ("Find programmes", [
        ("research", "University Research"),
        ("search", "Find Universities"),
        ("recommendations", "My Recommendations"),
        ("saved", "Saved Universities"),
        ("compare", "Compare"),
    ]),
    ("Apply", [
        ("applications", "My Applications"),
        ("planner", "Application Planner"),
        ("documents", "Documents"),
        ("sop", "SOP & CV Studio"),
    ]),
    ("Account", [
        ("profile", "My Profile"),
        ("settings", "Settings"),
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
    st.session_state["_scroll_top"] = True
    st.query_params["page"] = page
    st.rerun()


def _reset_scroll() -> None:
    """Scroll the main pane back to the top after a navigation.

    The public first page is several screens long, so a sign-in submitted from
    the bottom of it used to leave the dashboard scrolled halfway down. A tiny
    script in a zero-height iframe nudges the scroll container instead.
    """
    try:
        with st.container(key="sp_scroll_top"):
            st.iframe(
                "<script>const m=window.parent.document.querySelector('main');"
                "if(m){m.scrollTop=0;window.parent.scrollTo(0,0);}</script>",
                height=1,
            )
    except Exception:  # noqa: BLE001 - cosmetic only; never break sign-in over it
        pass

def logout() -> None:
    session.clear()                  # token, account, user AND the browser cookie
    st.query_params.clear()
    time.sleep(0.6)                  # let the browser delete the cookie
    st.rerun()


# --------------------------------------------------------------------------- chrome
def render_sidebar() -> None:
    """Sidebar navigation.

    The items are real Streamlit buttons (keyed `nav_*`) rather than `<a href>`
    links: clicking a plain link reloads the page and starts a brand-new
    Streamlit session, which logs the student out. `st.button` keeps the
    session — and therefore the login — intact.
    """
    user = st.session_state.get("user") or {}
    page = current_page()
    initials = "".join(p[0] for p in (user.get("full_name") or "S").split()[:2]).upper()

    st.sidebar.markdown(
        '<div class="sp-brand"><div class="sp-brand-name">'
        '<span class="sp-brand-mark">◆</span> StudyPath</div>'
        '<div class="sp-brand-sub">Study abroad planner</div></div>',
        unsafe_allow_html=True,
    )

    for group, items in NAV_GROUPS:
        st.sidebar.markdown(f'<p class="sp-nav-group">{group}</p>', unsafe_allow_html=True)
        for key, label in items:
            if st.sidebar.button(label, key=f"nav_{key}", use_container_width=True,
                                 type="primary" if key == page else "secondary"):
                st.query_params["page"] = key
                st.rerun()

    st.sidebar.markdown('<div class="sp-side-gap"></div>', unsafe_allow_html=True)
    st.sidebar.markdown(
        '<div class="sp-side-foot">'
        f'<b style="color:#e2e5ea">{initials}</b> · {user.get("full_name", "Student")}<br>'
        f'<span style="font-size:.7rem">{user.get("email", "")}</span>'
        '</div>',
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Sign out", key="nav_signout", use_container_width=True):
        logout()


# --------------------------------------------------------------------------- landing
_LANDING_ASSETS = Path(__file__).resolve().parent / "assets"


def _lp_image(name: str, alt: str = "") -> str:
    """Return a self-contained `<img>` for an illustration in `assets/`.

    The file is inlined as a base64 data URI so the landing page needs no static
    mount, no CDN and no network — it works the same offline, behind a proxy or
    inside a sandboxed preview.
    """
    import base64
    import mimetypes

    path = _LANDING_ASSETS / name
    try:
        blob = path.read_bytes()
    except OSError:
        return ""
    mime = mimetypes.guess_type(name)[0] or "image/jpeg"
    uri = f"data:{mime};base64," + base64.b64encode(blob).decode("ascii")
    return f'<img src="{uri}" alt="{alt}" loading="lazy" decoding="async">'


def render_landing() -> None:
    """Public front page.

    Full-bleed marketing layout: sticky header, two-column hero with an
    illustration, four image feature cards, a four-step "how it works" rail,
    sign-in panel, closing call to action and footer. Every in-page link is an
    anchor, so nothing reloads and no session is lost.
    """
    # Signed out there is no navigation yet. `theme_landing.py` hides the empty
    # sidebar via `.stApp:has(.st-key-lp)`, so no inline <style> element is
    # needed here (an extra markdown block would add Streamlit's container gap
    # above the header).
    lp = st.container(key="lp")
    with lp:
        # ---- sticky site header -------------------------------------------
        st.markdown(
            '<header class="sp-head">'
            '<a class="sp-logo" href="#top"><span class="glyph">◆</span> StudyPath</a>'
            '<nav class="sp-navlinks">'
            '<a href="#top">Home</a>'
            '<a href="#features">Explore Universities</a>'
            '<a href="#how">How It Works</a>'
            '</nav>'
            '<div class="sp-actions">'
            '<a class="quiet" href="#signin">Login</a>'
            '<a class="loud" href="#signin">Get Started</a>'
            '</div>'
            '</header>',
            unsafe_allow_html=True,
        )

        # ---- hero ----------------------------------------------------------
        st.markdown(
            '<section class="sp-lp-hero" id="top">'
            '<div>'
            '<div class="sp-lp-eyebrow">Study abroad, planned properly</div>'
            '<h1>Your Study Abroad Journey <em>Starts Here.</em></h1>'
            '<p class="lede">Discover universities that match your academic profile, budget '
            'and goals. Check admission eligibility and organize your applications in one '
            'place.</p>'
            '<div class="cta">'
            '<a class="go" href="#signin">Start your Profile →</a>'
            '<a class="see" href="#how">How it works</a>'
            '</div>'
            '<div class="sp-assure"><span>Free to use</span><span>No hidden fees</span>'
            '<span>Your data stays yours</span></div>'
            '</div>'
            '<figure class="art">'
            f'{_lp_image("hero.jpg", "Students walking through a university campus")}'
            '<figcaption class="tag"><b>◆</b> Built around your profile, not a brochure</figcaption>'
            '</figure>'
            '</section>',
            unsafe_allow_html=True,
        )

        # ---- main features --------------------------------------------------
        features = [
            ("feature-research.jpg", "University Research",
             "Explore universities, programs, fees and admission requirements."),
            ("feature-eligibility.jpg", "Eligibility Matching",
             "Check your academic compatibility with university requirements."),
            ("feature-planning.jpg", "Application Planning",
             "Get personalized checklists, tasks and deadlines."),
            ("feature-documents.jpg", "Document Management",
             "Organize documents and prepare application materials."),
        ]
        cards = ""
        for index, (image, title, body) in enumerate(features, start=1):
            cards += (
                '<article class="sp-feat">'
                f'<div class="pic">{_lp_image(image, title)}</div>'
                '<div class="body">'
                f'<div class="idx">{index}</div>'
                f'<h3>{title}</h3><p>{body}</p>'
                '</div>'
                '</article>'
            )
        st.markdown(
            '<section class="sp-sec" id="features">'
            '<div class="sp-kicker">Main features</div>'
            '<h2 class="sp-title">Everything you need, in one workspace</h2>'
            '<p class="sp-lede">From discovering the right program to sending a complete '
            'application — each stage has a place to live.</p>'
            f'<div class="sp-feats">{cards}</div>'
            '</section>',
            unsafe_allow_html=True,
        )

        # ---- how it works ---------------------------------------------------
        steps = [
            ("01", "Create your student profile",
             "Add your degree, grades, English score and budget once."),
            ("02", "Discover and match universities",
             "Get programs ranked ambitious, target, or safer for you."),
            ("03", "Check eligibility and compare programs",
             "See the published requirements next to your own numbers."),
            ("04", "Plan and track applications",
             "Follow a checklist and timeline counted back from each deadline."),
        ]
        items = ""
        for number, title, body in steps:
            items += (
                '<div class="item">'
                f'<div class="pin">{number}</div>'
                f'<div class="card"><h3>{title}</h3><p>{body}</p></div>'
                '</div>'
            )
        st.markdown(
            '<section class="sp-sec" id="how">'
            '<div class="sp-kicker">How StudyPath works</div>'
            '<h2 class="sp-title">Four steps from first search to submitted</h2>'
            '<p class="sp-lede">Answer the basics once. StudyPath does the checking, the '
            'ranking and the deadline math.</p>'
            f'<div class="sp-flow">{items}</div>'
            '</section>',
            unsafe_allow_html=True,
        )

        # ---- sign in / create account ---------------------------------------
        auth = st.container(key="lp_auth")
        with auth:
            st.markdown('<div id="signin"></div>', unsafe_allow_html=True)
            auth_left, auth_right = st.columns([1, 1], gap="large")
            with auth_left:
                st.markdown(
                    '<div class="intro">'
                    '<div class="sp-kicker">Get started</div>'
                    '<div class="title">Sign in or create an account</div>'
                    '<p class="lede">One account keeps your profile, matches, shortlist, '
                    'documents and deadlines together on any device.</p>'
                    '<div class="demo"><b>Just exploring?</b>'
                    '<span>Demo account — <code>demo@studypath.app</code> / '
                    '<code>demo1234</code></span></div>'
                    '</div>',
                    unsafe_allow_html=True,
                )
            with auth_right:
                tab_login, tab_register = st.tabs(["Sign in", "Create account"])
                with tab_login:
                    with st.form("login_form"):
                        email = st.text_input("Email", placeholder="you@example.com")
                        password = st.text_input("Password", type="password", placeholder="••••••••")
                        submitted = st.form_submit_button("Sign in", type="primary",
                                                          use_container_width=True)
                    if submitted:
                        try:
                            result = api().login(email.strip(), password)
                            session.adopt_login(result)              # writes the cookie
                            st.session_state["user"] = result["user"]
                            time.sleep(0.6)                          # <-- the pause goes HERE, before go()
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
                                session.adopt_login(result)
                                st.session_state["user"] = result["user"]
                                time.sleep(0.6)
                                go("profile")
                            except ApiError as exc:
                                st.error(exc.message)

        # ---- closing call to action -------------------------------------------
        st.markdown(
            '<div class="sp-outro">'
            '<div>'
            '<h2>Your next application starts with one profile.</h2>'
            '<p>Three minutes to fill in, then a ranked list of programs you can get into — '
            'and a plan to reach them.</p>'
            '</div>'
            '<a href="#signin">Create your free account →</a>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- footer ------------------------------------------------------------
        st.markdown(
            '<div class="sp-lp-markdown">'
            '<div class="sp-foot">'
            '<div><div class="brand"><em>◆</em> StudyPath</div>'
            '<p>Study-abroad planning for students who would rather check than guess.</p></div>'
            '<div><div class="cap">Product</div><ul>'
            '<li><a href="#features">Explore Universities</a></li>'
            '<li><a href="#how">How It Works</a></li>'
            '<li><a href="#signin">Login</a></li>'
            '</ul></div>'
            '<div><div class="cap">Good to know</div><ul>'
            '<li><a href="#signin">Demo account</a></li>'
            '<li><a href="#top">Back to top</a></li>'
            '</ul></div>'
            '</div>'
            '<div class="sp-bottom">'
            '<span>© StudyPath</span>'
            '<span>Listed fees and deadlines are indicative — always confirm on the official program page.</span>'
            '</div>'
            '</div>',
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
        research_view,
        saved_view,
        search_view,
        settings_view,
        sop_view,
    )

    routes = {
        "dashboard": dashboard_view.render,
        "search": search_view.render,
        "recommendations": recommendations_view.render,
        "research": research_view.render,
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
    session.restore_from_cookie(api)
    if not st.session_state.get("token"):
        render_landing()
        return

    if "user" not in st.session_state:
        try:
            st.session_state["user"] = api().me()
        except ApiError:
            logout()
            return

    render_sidebar()
    render_page(current_page())
    if st.session_state.pop("_scroll_top", False):
        _reset_scroll()


main()