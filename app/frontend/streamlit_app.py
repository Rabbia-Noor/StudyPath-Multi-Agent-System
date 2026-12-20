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
def _lp_catalog() -> dict:
    """Everything the first page shows is read from the seeded catalogue.

    No counts, countries, fields, fees or deadlines are typed into the HTML, so
    the landing page cannot drift away from the data the app actually uses.
    """
    try:
        from app.services.catalog import list_programs
        programs = list_programs()
    except Exception:  # noqa: BLE001 - the landing page must never crash on a read
        programs = []

    if not programs:
        return {"ready": False}

    from app.domain.scoring import estimate_annual_cost

    countries: dict[str, int] = {}
    fields: dict[str, int] = {}
    scholarships = 0
    for prog in programs:
        countries[prog["country"]] = countries.get(prog["country"], 0) + 1
        fields[prog["field"]] = fields.get(prog["field"], 0) + 1
        scholarships += len(prog.get("scholarships") or [])

    # three real programmes, one per match bucket, used for the hero mock-up
    def cost_of(prog: dict) -> float:
        try:
            return float(estimate_annual_cost(prog, {}) or 0)
        except Exception:  # noqa: BLE001
            return float(prog.get("annual_tuition") or 0)

    tuition = sorted(float(prog.get("annual_tuition") or 0) for prog in programs)
    samples: list[dict] = []
    for bucket in ("safer", "target", "ambitious"):
        pool = [prog for prog in programs
                if prog["country"] not in {s["country"] for s in samples}]
        if not pool:
            pool = programs
        if bucket == "safer":
            pick = min(pool, key=lambda prog: (cost_of(prog), prog["annual_tuition"] or 0))
        elif bucket == "ambitious":
            pick = max(pool, key=lambda prog: (cost_of(prog), prog["annual_tuition"] or 0))
        else:
            median_cost = tuition[len(tuition) // 2]
            pick = min(pool, key=lambda prog: abs((cost_of(prog)) - median_cost))
        samples.append({
            "bucket": bucket,
            "university": pick["university_name"],
            "country": pick["country"],
            "tuition": pick["annual_tuition"] or 0,
            "currency": pick.get("currency") or "EUR",
            "deadline": pick["application_deadline"],
            "intakes": pick.get("intakes") or [],
        })

    # "next deadline" must still be ahead of us, otherwise the page would
    # advertise a date that has already passed.
    from datetime import date as _date

    today = _date.today().isoformat()
    upcoming = sorted({str(prog["application_deadline"]) for prog in programs
                       if str(prog["application_deadline"]) >= today})
    deadlines = sorted(str(prog["application_deadline"]) for prog in programs)
    deadline = (upcoming or deadlines)[0]
    has_doctoral = any((prog.get("degree_level") or "").lower().startswith("doctor") for prog in programs)

    top_field = max(fields.items(), key=lambda kv: (kv[1], kv[0]))[0]

    return {
        "ready": True,
        "top_field": top_field,
        "programs": len(programs),
        "universities": len({prog["university_id"] for prog in programs}),
        "countries": countries,
        "country_count": len(countries),
        "fields": fields,
        "scholarships": scholarships,
        "tuition_min": tuition[0],
        "tuition_max": tuition[-1],
        "tuition_points": tuition,
        "currency": programs[0].get("currency") or "EUR",
        "deadline": deadline,
        "samples": samples,
        "has_doctoral": has_doctoral,
    }


def _lp_money(value: float, currency: str = "EUR") -> str:
    symbol = {"EUR": "€", "USD": "$", "GBP": "£"}.get(currency, "")
    amount = int(round(value))
    formatted = f"{amount:,}"
    return f"{symbol}{formatted}" if symbol else f"{formatted} {currency}"


def _lp_sparkline(values: list[float], width: int = 300, height: int = 34) -> str:
    """Tiny inline SVG trend line drawn from a real numeric series.

    Used on the landing page so the mock-up shows a shape instead of a static
    text block. Pure SVG — no plotting library, no network, no hardcoded data.
    """
    series = [float(v) for v in values if v is not None]
    if len(series) < 2:
        return ""
    low, high = min(series), max(series)
    span = (high - low) or 1.0
    pad = 4.0
    step = (width - 2 * pad) / (len(series) - 1)
    points = [(pad + index * step, height - pad - (value - low) / span * (height - 2 * pad))
              for index, value in enumerate(series)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    area = f"M{points[0][0]:.1f},{height} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points) + \
           f" L{points[-1][0]:.1f},{height} Z"
    last_x, last_y = points[-1]
    return (
        f'<svg class="sp-spark" viewBox="0 0 {width} {height}" preserveAspectRatio="none" '
        f'role="img" aria-label="Tuition across the catalogue, lowest to highest">'
        f'<path class="fill" d="{area}"></path>'
        f'<path class="line" d="M' + " L".join(f"{x:.1f},{y:.1f}" for x, y in points) + '"></path>'
        f'<circle cx="{last_x:.1f}" cy="{last_y:.1f}" r="3"></circle>'
        '</svg>'
    )


def _lp_date(iso: str) -> str:
    try:
        from datetime import date
        parsed = date.fromisoformat(str(iso)[:10])
        return f"{parsed.day} {parsed:%b %Y}"
    except Exception:  # noqa: BLE001
        return str(iso)


def render_landing() -> None:
    """Public front page.

    A real marketing site: sticky header, hero with a mock-up built from real
    catalogue rows, a proof strip, how it works, a catalogue snapshot, a bento
    grid of what the app does, sign-in, one closing call to action and a footer.
    Every in-page link is an anchor, so nothing reloads and no session is lost.
    """
    data = _lp_catalog()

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
            '<a href="#how">How it works</a>'
            '<a href="#catalogue">Catalogue</a>'
            '<a href="#features">Features</a>'
            '</nav>'
            '<div class="sp-actions">'
            '<a class="quiet" href="#signin">Sign in</a>'
            '<a class="loud" href="#signin">Get started</a>'
            '</div>'
            '</header>',
            unsafe_allow_html=True,
        )

        # ---- hero --------------------------------------------------------
        if data["ready"]:
            rows = ""
            for sample in data["samples"]:
                rows += (
                    f'<div class="pick">'
                    f'<span class="dot {sample["bucket"]}"></span>'
                    f'<div class="what"><b>{_lp_escape(sample["university"])}</b>'
                    f'<i>{_lp_escape(sample["country"])} · '
                    f'{_lp_money(sample["tuition"], sample["currency"])} / year</i></div>'
                    f'<span class="badge {sample["bucket"]}">{sample["bucket"].title()}</span>'
                    f'</div>'
                )
            intake = next((i for i in (data["samples"][0]["intakes"] or []) if i), "")
            spark = _lp_sparkline(data["tuition_points"])
            mock = (
                '<div class="sp-mock">'
                '<div class="tbar"><i></i><i></i><i></i><span>Your matches</span></div>'
                '<div class="screen">'
                f'<div class="screen-head"><b>{_lp_escape(data["top_field"])}</b>'
                f'<span>{_lp_escape(intake) or "Your intake"}</span></div>'
                f'{spark}'
                f'{rows}'
                '<div class="screen-foot">'
                '<span>Requirements checked against your profile</span>'
                f'<b>Next deadline {_lp_date(data["deadline"])} →</b>'
                '</div></div></div>'
            )
            proof = (
                '<div class="sp-proof">'
                f'<div class="cell"><b>{data["programs"]}</b><span>programmes with published requirements</span></div>'
                f'<div class="cell"><b>{data["universities"]}</b>'
                f'<span>universities in {data["country_count"]} countries</span></div>'
                f'<div class="cell"><b>{data["scholarships"]}</b><span>scholarships in the catalogue</span></div>'
                f'<div class="cell"><b>{_lp_money(data["tuition_min"], data["currency"])}'
                f'<em> – {_lp_money(data["tuition_max"], data["currency"])}</em></b>'
                '<span>annual tuition range</span></div>'
                '</div>'
            )
        else:
            mock = ""
            proof = ""

        st.markdown(
            '<div class="sp-lp-hero" id="top">'
            '<div>'
            '<div class="sp-lp-eyebrow">Study abroad, planned properly</div>'
            '<h1>Find the right university.<br>Then actually <em>get in.</em></h1>'
            '<p class="lede">StudyPath holds your grades, English score and budget against the '
            'published requirements of every programme, shows which ones you qualify for, and '
            'builds a deadline-driven plan for the ones you pick.</p>'
            '<div class="cta">'
            '<a class="go" href="#signin">Start your profile →</a>'
            '<a class="see" href="#how">See how it works</a>'
            '</div>'
            '<div class="sp-assure"><span>Free to use</span><span>No hidden fees</span>'
            '<span>Your data stays yours</span></div>'
            '</div>'
            f'{mock}'
            f'{proof}'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- how it works -------------------------------------------------
        st.markdown(
            '<section class="sp-sec" id="how">'
            '<div class="sp-kicker">How it works</div>'
            '<h2 class="sp-title">Three steps, in plain language</h2>'
            '<p class="sp-lede">Answer the basics once. StudyPath does the checking, the '
            'ranking and the deadline maths.</p>'
            '<div class="sp-flow">'
            '<div class="item"><div class="pin">1</div><h3>Create your profile</h3>'
            '<p>Academic background, English test score, study preferences and budget — about '
            'three minutes, editable at any time.</p></div>'
            '<div class="item"><div class="pin">2</div><h3>Get matched programmes</h3>'
            '<p>Each programme\'s published requirements are compared with your profile and '
            'ranked Ambitious, Target or Safer, with the source you can open.</p></div>'
            '<div class="item"><div class="pin">3</div><h3>Plan your applications</h3>'
            '<p>Every programme you pick gets a document checklist, a gap analysis, an SOP '
            'outline and a timeline counted back from the deadline.</p></div>'
            '</div>'
            '</section>',
            unsafe_allow_html=True,
        )

        # ---- catalogue snapshot (live counts) -----------------------------
        if data["ready"]:
            country_chips = "".join(
                f'<span>{_lp_escape(name)} · {count}</span>'
                for name, count in sorted(data["countries"].items(), key=lambda kv: (-kv[1], kv[0]))
            )
            field_chips = "".join(
                f'<span>{_lp_escape(name)} · {count}</span>'
                for name, count in sorted(data["fields"].items(), key=lambda kv: (-kv[1], kv[0]))
            )
            if data["has_doctoral"]:
                field_chips += '<span>Doctoral level</span>'
            st.markdown(
                '<section class="sp-sec" id="catalogue">'
                '<div class="sp-kicker">The catalogue</div>'
                '<h2 class="sp-title">What StudyPath is comparing you against</h2>'
                '<p class="sp-lede">Every entry carries the same facts: tuition, deadline, '
                'intake, English requirement and the entry criteria it was checked against.</p>'
                '<div class="sp-snapshot">'
                f'<div class="card"><div class="cap">Countries</div>'
                f'<div class="chips">{country_chips}</div></div>'
                f'<div class="card"><div class="cap">Fields</div>'
                f'<div class="chips">{field_chips}</div></div>'
                f'<div class="card range"><div class="cap">Tuition</div>'
                f'<b>{_lp_money(data["tuition_min"], data["currency"])} – '
                f'{_lp_money(data["tuition_max"], data["currency"])}</b>'
                '<div class="meter"></div>'
                '<span>per year, across the catalogue</span></div>'
                '</div>'
                '</section>',
                unsafe_allow_html=True,
            )

        # ---- what you get (bento) -----------------------------------------
        st.markdown(
            '<section class="sp-sec" id="features">'
            '<div class="sp-kicker">What you get</div>'
            '<h2 class="sp-title">One workspace for the whole season</h2>'
            '<p class="sp-lede">Eligibility, cost, documents, deadlines and the writing that '
            'ties them together.</p>'
            '<div class="sp-bento">'
            '<div class="tile feature"><div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v16"/><path d="M6 8h12"/><path d="M6 8l-3 6h6z"/><path d="M18 8l-3 6h6z"/><path d="M8 20h8"/></svg></div><div>'
            '<h4>Honest eligibility</h4><p>CGPA, degree and English requirements are compared '
            'with the published thresholds, not guessed. Where a number is not published it '
            'says “needs confirmation”.</p></div></div>'
            '<div class="tile feature"><div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.2"/><path d="M15.4 9.2a4 4 0 100 5.6"/><path d="M7.4 11.2h5.8"/><path d="M7.4 13.6h5.8"/></svg></div><div>'
            '<h4>Full cost picture</h4><p>Tuition plus estimated living costs in one figure, '
            'with the scholarships you qualify for already flagged.</p></div></div>'
            '<div class="tile"><div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z"/><path d="M14 3v5h5"/><path d="M9 13.5l2 2 4-4"/></svg></div>'
            '<h4>Document gaps</h4><p>Upload what you have; StudyPath lists exactly what is '
            'still missing per application.</p></div>'
            '<div class="tile"><div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="13.5" r="7.5"/><path d="M12 10v3.8l2.4 1.6"/><path d="M9.5 3h5"/><path d="M12 3v3"/></svg></div>'
            '<h4>Dated timeline</h4><p>Every task is dated backwards from the programme '
            'deadline, so you know what to do this week.</p></div>'
            '<div class="tile"><div class="icon"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4l10-10a2.8 2.8 0 00-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg></div>'
            '<h4>SOP &amp; CV studio</h4><p>Outline, draft and check your statement and CV '
            'against what each programme asks for.</p></div>'
            '</div>'
            '</section>',
            unsafe_allow_html=True,
        )

        # ---- sign in / create account -------------------------------------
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

        # ---- closing call to action ---------------------------------------
        st.markdown(
            '<div class="sp-outro">'
            '<div>'
            '<h2>Your next application starts with one profile.</h2>'
            '<p>Three minutes to fill in, then a ranked list of programmes you can get into — '
            'and a plan to reach them.</p>'
            '</div>'
            '<a href="#signin">Create your free account →</a>'
            '</div>',
            unsafe_allow_html=True,
        )

        # ---- footer --------------------------------------------------------
        st.markdown(
            '<div class="sp-foot">'
            '<div><div class="brand"><em>◆</em> StudyPath</div>'
            '<p>Study-abroad planning for students who would rather check than guess.</p></div>'
            '<div><div class="cap">Product</div><ul>'
            '<li><a href="#how">How it works</a></li>'
            '<li><a href="#catalogue">Catalogue</a></li>'
            '<li><a href="#features">Features</a></li>'
            '<li><a href="#signin">Sign in</a></li>'
            '</ul></div>'
            '<div><div class="cap">Good to know</div><ul>'
            '<li><a href="#signin">Demo account</a></li>'
            '<li><a href="#top">Back to top</a></li>'
            '</ul></div>'
            '</div>'
            '<div class="sp-bottom">'
            '<span>© StudyPath</span>'
            '<span>Catalogue values are illustrative — confirm on the official programme page.</span>'
            '</div>',
            unsafe_allow_html=True,
        )


def _lp_escape(value: object) -> str:
    import html

    return html.escape(str(value if value is not None else ""))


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
