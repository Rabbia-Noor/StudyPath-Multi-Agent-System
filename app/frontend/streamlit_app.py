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
    st.session_state.pop("token", None)
    st.session_state.pop("user", None)
    st.query_params.clear()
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
def _lp_catalog_facts() -> tuple[int, int, int]:
    """Live counts from the seeded catalog so the landing copy never goes stale."""
    try:
        from app.services.catalog import catalog_stats
        stats = catalog_stats()
        return (int(stats.get("programs") or 23),
                int(stats.get("universities") or 20),
                int(stats.get("scholarships") or 31))
    except Exception:  # noqa: BLE001 - landing page must never crash on a stats read
        return (23, 20, 31)


def render_landing() -> None:
    """Public front page — a real marketing site: sticky header, hero, proof,
    how it works, what you get, sign in, FAQ-style CTA and footer.

    Every nav item is an in-page anchor, so the links actually jump to the
    section they name without reloading (which would drop a session).
    """
    programs, universities, scholarships = _lp_catalog_facts()
    countries = 6

    # Signed out there is no navigation yet — hide the empty sidebar so the
    # first screen reads like a website rather than an empty app shell.
    st.markdown(
        "<style>[data-testid='stSidebar']{display:none !important;}"
        "[data-testid='stSidebarCollapsedControl'],"
        "[data-testid='collapsedControl']{display:none !important;}"
        "[data-testid='stToolbar'],[data-testid='stDecoration']{display:none !important;}"
        ".block-container{max-width:1180px !important;margin:0 auto;padding-top:0 !important;}</style>",
        unsafe_allow_html=True,
    )

    lp = st.container(key="lp")

    with lp:
        # ---- sticky site header
        st.markdown(
            '<div class="sp-site-head">'
            '<a class="sp-site-logo" href="#top"><span class="mark">◆</span> StudyPath</a>'
            '<nav class="sp-site-nav">'
            '<a href="#how">How it works</a>'
            '<a href="#what">What you get</a>'
            '<a href="#matches">Programmes</a>'
            '<a href="#faq">Questions</a>'
            '</nav>'
            '<div class="sp-site-cta">'
            '<a class="ghost" href="#signin">Sign in</a>'
            '<a class="solid" href="#signin">Get started free</a>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- hero with product mock-up
        st.markdown(
            '<div class="sp-lp-hero" id="top">'
            '<div>'
            '<div class="eyebrow">Study abroad, planned properly</div>'
            '<h1>Find the right university.<br>'
            'Then actually <span class="accent">get in.</span></h1>'
            '<p>StudyPath compares your grades, English test scores and budget against the '
            'published requirements of every programme, then builds a deadline-driven plan '
            'for the ones you choose. No guesswork, no spreadsheets.</p>'
            '<div class="cta-row">'
            '<a class="primary" href="#signin">Start your profile →</a>'
            '<a class="secondary" href="#how">See how it works</a>'
            '</div>'
            '<div class="hero-note">'
            '<span>✓ Free to use</span>'
            '<span>✓ No application fees hidden</span>'
            '<span>✓ Your data stays yours</span>'
            '</div>'
            '</div>'
            '<div class="sp-mock">'
            '<div class="bar-crumbs"><i></i><i></i><i></i><span>Your matches</span></div>'
            '<div class="sheet">'
            '<div class="sheet-head"><b>Masters in Computer Science</b>'
            '<span>Fall 2027</span></div>'
            '<div class="pick">'
            '<span class="dot g"></span>'
            '<div class="txt"><b>Sapienza University of Rome</b>'
            '<i>Italy · €2,900 / year</i></div>'
            '<span class="tag g">Safer</span></div>'
            '<div class="pick">'
            '<span class="dot a"></span>'
            '<div class="txt"><b>RWTH Aachen University</b>'
            '<i>Germany · €0 / year</i></div>'
            '<span class="tag a">Target</span></div>'
            '<div class="pick">'
            '<span class="dot r"></span>'
            '<div class="txt"><b>Delft University of Technology</b>'
            '<i>Netherlands · €22,400 / year</i></div>'
            '<span class="tag r">Ambitious</span></div>'
            '<div class="sheet-foot">'
            '<span>Requirements checked against your profile</span>'
            '<b>Deadline 15 Jan →</b></div>'
            '</div></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- proof strip
        st.markdown(
            '<div class="sp-strip">'
            f'<div class="card"><b>{programs}</b><span>programmes with published requirements</span></div>'
            f'<div class="card"><b>{universities}</b><span>universities in {countries} countries</span></div>'
            f'<div class="card"><b>{scholarships}</b><span>scholarships matched to your profile</span></div>'
            '<div class="card"><b>3 <em>min</em></b><span>to fill in your profile</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- how it works
        st.markdown(
            '<section class="sp-lp-sec" id="how">'
            '<div class="sp-lp-kicker">How it works</div>'
            '<h2 class="sp-lp-title">Three steps, in plain language</h2>'
            '<p class="sp-lp-lede">No forms you have already filled in twice, no test you have '
            'to guess at. Answer the basics once and StudyPath does the checking.</p>'
            '</section>'
            '<div class="sp-steps-wrap sp-reveal">'
            '<div class="sp-stepcard"><div class="num">1</div>'
            '<h3>Create your profile</h3>'
            '<p>A short four-step form: academic background, English test scores, study '
            'preferences and your budget. About three minutes, and you can edit anything later.</p>'
            '</div>'
            '<div class="sp-stepcard"><div class="num">2</div>'
            '<h3>Get matched programmes</h3>'
            '<p>StudyPath checks each programme\'s published requirements against your profile '
            'and ranks them Ambitious, Target or Safer — with the source you can open and verify.</p>'
            '</div>'
            '<div class="sp-stepcard"><div class="num">3</div>'
            '<h3>Plan your applications</h3>'
            '<p>Pick the ones you like. Each gets a document checklist, a gap analysis of what '
            'is missing, an SOP outline and a timeline counted back from the deadline.</p>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- what you get
        st.markdown(
            '<section class="sp-lp-sec" id="what">'
            '<div class="sp-lp-kicker">What you get</div>'
            '<h2 class="sp-lp-title">Everything between “where should I apply?” '
            'and “it is submitted”</h2>'
            '<p class="sp-lp-lede">A single workspace for the whole application season: '
            'eligibility, cost, documents, deadlines and the writing that ties it together.</p>'
            '</section>'
            '<div class="sp-featgrid">'
            '<div class="sp-feature"><div class="ic">⚖</div><div>'
            '<b>Honest eligibility</b><span>CGPA, degree and English requirements are compared '
            'against the published thresholds — not guessed. Anything unclear is marked '
            '“needs confirmation”.</span></div></div>'
            '<div class="sp-feature"><div class="ic">€</div><div>'
            '<b>Real cost picture</b><span>Tuition plus estimated living costs in one number, '
            'with the scholarships that match your profile flagged.</span></div></div>'
            '<div class="sp-feature"><div class="ic">⎘</div><div>'
            '<b>Document gap analysis</b><span>Upload what you have. StudyPath tells you exactly '
            'which required documents are still missing for each application.</span></div></div>'
            '<div class="sp-feature"><div class="ic">⏱</div><div>'
            '<b>A timeline, not a todo list</b><span>Every task has a due date worked backwards '
            'from the programme deadline, so you always know what to do this week.</span></div></div>'
            '<div class="sp-feature"><div class="ic">✎</div><div>'
            '<b>SOP &amp; CV studio</b><span>Outline, draft and check your statement of purpose '
            'and curriculum vitae against what each programme actually asks for.</span></div></div>'
            '<div class="sp-feature"><div class="ic">⇄</div><div>'
            '<b>Side-by-side compare</b><span>Put two programmes next to each other and see '
            'tuition, deadline, English requirement and eligibility at a glance.</span></div></div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- programme coverage (real counts, straight from the catalogue)
        st.markdown(
            '<section class="sp-lp-sec" id="matches">'
            '<div class="sp-lp-kicker">Where StudyPath looks</div>'
            '<h2 class="sp-lp-title">You get the map before you pay a single euro</h2>'
            '<p class="sp-lp-lede">Every programme in the catalogue carries the same facts: '
            'tuition, deadline, intake, English requirement and the published entry criteria '
            'it was checked against.</p>'
            '</section>'
            '<div class="sp-coverage">'
            '<div class="cov-col"><div class="fh">Countries</div>'
            '<div class="chips"><span>Germany</span><span>Italy</span><span>Netherlands</span>'
            '<span>Sweden</span><span>Finland</span><span>Poland</span></div></div>'
            '<div class="cov-col"><div class="fh">Fields</div>'
            '<div class="chips"><span>Computer Science</span><span>Artificial Intelligence</span>'
            '<span>Data Science</span><span>Masters</span><span>Doctoral</span></div></div>'
            '<div class="cov-col"><div class="fh">Costs in the catalogue</div>'
            '<div class="cov-fact"><b>€0 – €22,400</b><span>annual tuition range</span></div>'
            '</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- sign in / create account
        auth = st.container(key="lp_auth")
        with auth:
            st.markdown('<div id="signin"></div>', unsafe_allow_html=True)
            auth_left, auth_right = st.columns([1, 1], gap="large")
            with auth_left:
                st.markdown(
                    '<div class="sp-lp-kicker">Get started</div>'
                    '<h2 class="sp-auth-title">Sign in or create an account</h2>'
                    '<p class="sp-auth-lede">One account keeps your profile, matched '
                    'programmes, saved shortlist, documents and deadlines in one place — on '
                    'any device.</p>'
                    '<div class="sp-demo-hint"><b>Just exploring?</b> Use the demo account — '
                    'email <b>demo@studypath.app</b>, password <b>demo1234</b>. It already has '
                    'a sample profile, shortlist and application plan.</div>',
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
            '<p class="sp-muted" style="margin:.9rem 0 0;font-size:.74rem">Your profile and '
            'documents belong to your own account. Programme data is a sample catalog compiled '
            'for this project — always confirm fees and deadlines on the official programme page.</p>',
            unsafe_allow_html=True,
        )

        # ---- quote
        st.markdown(
            '<div class="sp-quote">'
            '<p>“I stopped juggling five spreadsheets and a notes app. Everything — the shortlist, '
            'the fees, the deadline I would have missed — was on one screen.”</p>'
            '<span>— what StudyPath is built to replace</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- FAQ
        st.markdown(
            '<section class="sp-lp-sec" id="faq">'
            '<div class="sp-lp-kicker">Questions</div>'
            '<h2 class="sp-lp-title">The things students ask before signing up</h2>'
            '</section>'
            '<div class="sp-faq">'
            '<details><summary>Does StudyPath apply on my behalf?</summary>'
            '<p>No. You stay in control and submit through each university\'s own portal. '
            'StudyPath tells you what is required, flags what is missing and keeps the '
            'deadlines in one place — then you send the application yourself.</p></details>'
            '<details><summary>How do you decide whether I am eligible?</summary>'
            '<p>Each programme stores the entry criteria it publishes — minimum CGPA, required '
            'degree, English test scores, and any mandatory documents. Your profile is compared '
            'against those values directly, so the answer is explainable: you can see the '
            'requirement and your own number side by side. Where a value is not published, it '
            'says “needs confirmation” instead of guessing.</p></details>'
            '<details><summary>Are the deadlines and fees guaranteed?</summary>'
            '<p>They are taken from the programme pages and marked with the date they were '
            'checked. Universities do change fees and deadlines, so every match links to the '
            'official page — always confirm there before you submit.</p></details>'
            '<details><summary>What does it cost?</summary>'
            '<p>Nothing. Creating an account, matching, the planner and the document checklist '
            'are all included. There are no application fees collected by StudyPath.</p></details>'
            '<details><summary>Who can see my documents?</summary>'
            '<p>Only you. Documents, profile details and applications belong to your account, '
            'and nothing is shared with universities until you send it yourself.</p></details>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- final CTA
        st.markdown(
            '<div class="sp-cta-final">'
            '<div>'
            '<h2>Your next application starts with one profile.</h2>'
            '<p>Three minutes to fill it in, then a ranked list of programmes you can actually '
            'get into — and a plan to get there.</p>'
            '</div>'
            '<a href="#signin">Create your free account →</a>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- footer
        st.markdown(
            '<div class="sp-site-foot">'
            '<div><div class="brand"><em>◆</em> StudyPath</div>'
            '<p>A study-abroad planner for students who would rather check than guess. '
            'Requirements in, plan out.</p></div>'
            '<div><div class="fh">Product</div><ul>'
            '<li><a href="#how">How it works</a></li>'
            '<li><a href="#what">What you get</a></li>'
            '<li><a href="#matches">Programmes</a></li>'
            '<li><a href="#signin">Sign in</a></li>'
            '</ul></div>'
            '<div><div class="fh">Explore</div><ul>'
            '<li><a href="#top">Back to top</a></li>'
            '<li><a href="#faq">Questions</a></li>'
            '<li><a href="#signin">Get started</a></li>'
            '</ul></div>'
            '<div><div class="fh">Good to know</div><ul>'
            '<li><a href="#signin">Demo account</a></li>'
            '<li><a href="#faq">Sample catalogue</a></li>'
            '</ul></div>'
            '</div>'
            '<div class="sp-foot-base">'
            '<span>© StudyPath · study-abroad planning, made explicit</span>'
            '<span>Built for students, not for spreadsheets.</span>'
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
