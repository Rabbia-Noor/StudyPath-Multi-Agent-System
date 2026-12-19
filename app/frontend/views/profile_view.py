"""Student profile — a four-step wizard (academic → language → preferences → finance)."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui

COUNTRIES = [
    "Germany", "Italy", "Poland", "Netherlands", "Sweden", "Finland", "Austria", "Belgium",
    "Spain", "Portugal", "France", "Ireland", "Switzerland", "United Kingdom", "Denmark",
    "Norway", "Czechia", "Hungary", "Estonia", "Türkiye", "United States", "Canada",
    "Australia", "China", "Japan", "South Korea", "Malaysia", "UAE",
]
DEGREES = ["BS", "BSc", "BE", "B.Tech", "BA", "MBA", "MS", "MSc", "M.Tech", "MA", "PhD"]
TARGET_DEGREES = ["Masters", "Doctoral", "Bachelors", "Diploma"]
INTAKES = ["Flexible", "Fall 2027", "Spring 2027", "Fall 2026", "Spring 2028"]
SCHOLARSHIP_OPTS = [
    "Fully funded preferred", "Partial scholarship acceptable",
    "Self-funded is also possible", "Any available funding",
]
CURRENCIES = ["EUR", "USD", "GBP", "PKR", "INR", "SEK", "CAD", "AUD"]

STEP_TITLES = ["Academic background", "Language & qualifications",
               "Study preferences", "Financial information"]


def render(api: Api) -> None:
    ui.page_header("Create your student profile",
                   "This structured profile is the main input to the research agent. "
                   "You can edit it at any time — rerunning matching never loses your saved programmes.",
                   "Profile setup")

    try:
        bundle = api.get_profile()
    except ApiError as exc:
        st.error(exc.message)
        return

    profile = bundle.get("profile") or {}
    prefs = bundle.get("preferences") or {}
    completion = bundle.get("completion") or {}

    # ---- completion bar
    cols = st.columns([3, 1])
    with cols[0]:
        st.markdown(
            f'<div style="display:flex;justify-content:space-between;font-size:.8rem;margin-bottom:.3rem">'
            f'<b style="color:#0f172a">Profile completion</b><span style="color:#475569">{completion.get("percent", 0)}%</span>'
            f'</div>' + ui.progress_bar(completion.get("percent", 0),
                                        "green" if completion.get("percent", 0) >= 80 else ""),
            unsafe_allow_html=True,
        )
    with cols[1]:
        if completion.get("missing"):
            st.caption("Missing: " + ", ".join(completion["missing"][:4]))

    # ---- step indicator
    current = st.session_state.setdefault("profile_step", 1)
    st.markdown(
        '<div class="sp-steps">'
        + "".join(
            f'<div class="sp-step {"on" if i == current else "done" if i < current else ""}">'
            f'{i}. {title}</div>'
            for i, title in enumerate(STEP_TITLES, start=1)
        )
        + "</div>",
        unsafe_allow_html=True,
    )

    if current == 1:
        _step_academic(api, profile)
    elif current == 2:
        _step_language(api, profile)
    elif current == 3:
        _step_preferences(api, prefs)
    else:
        _step_finance(api, prefs)

    # ---- step controls
    st.write("")
    c1, c2, c3 = st.columns([1, 1, 4])
    with c1:
        if current > 1 and st.button("← Back", use_container_width=True):
            st.session_state["profile_step"] = current - 1
            st.rerun()
    with c2:
        if current < 4 and st.button("Next →", type="primary", use_container_width=True):
            st.session_state["profile_step"] = current + 1
            st.rerun()
    with c3:
        if current == 4 and st.button("Save profile & find universities", type="primary"):
            st.session_state["profile_step"] = 1
            st.query_params["page"] = "search"
            st.rerun()


# --------------------------------------------------------------------------- steps
def _num(value: float | None) -> float:
    return float(value) if value is not None else 0.0


def _step_academic(api: Api, profile: dict) -> None:
    with st.form("academic_form"):
        c1, c2 = st.columns(2)
        with c1:
            degree = st.selectbox("Degree", DEGREES,
                                  index=DEGREES.index(profile["degree"])
                                  if profile.get("degree") in DEGREES else 0)
            major = st.text_input("Major / field of study", value=profile.get("major") or "",
                                  placeholder="Computer Science")
            university = st.text_input("University", value=profile.get("university_name") or "",
                                       placeholder="NUST, Islamabad")
        with c2:
            cgpa = st.number_input("CGPA / percentage", min_value=0.0, max_value=100.0,
                                   value=_num(profile.get("cgpa")), step=0.01)
            scales = [4.0, 5.0, 10.0, 100.0]
            scale = st.selectbox("Grading scale", scales,
                                 index=scales.index(profile["cgpa_scale"])
                                 if profile.get("cgpa_scale") in scales else 0,
                                 format_func=lambda v: f"{v:g} scale")
            year = st.number_input("Graduation year (or expected)",
                                   min_value=1990, max_value=2040,
                                   value=int(profile.get("graduation_year") or 2026))
        spec = st.text_input("Relevant subjects / specialisation (optional)",
                             value=profile.get("specialization") or "",
                             placeholder="Machine learning, databases, algorithms")

        if st.form_submit_button("Save academic background", type="primary"):
            try:
                api.put_profile({
                    "degree": degree, "major": major.strip() or None,
                    "university_name": university.strip() or None,
                    "cgpa": cgpa or None, "cgpa_scale": scale,
                    "graduation_year": year, "specialization": spec.strip() or None,
                })
                st.success("Academic background saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.markdown(
        '<p class="sp-muted">Your CGPA is compared against each programme\'s published threshold '
        'after conversion to a 4.0 scale. The conversion is approximate and is labelled as such in '
        'the results.</p>', unsafe_allow_html=True,
    )


def _step_language(api: Api, profile: dict) -> None:
    with st.form("language_form"):
        c1, c2 = st.columns(2)
        with c1:
            has_ielts = st.checkbox("I have an IELTS score",
                                    value=profile.get("ielts") is not None)
            ielts = st.number_input("IELTS overall band", min_value=0.0, max_value=9.0,
                                    value=_num(profile.get("ielts")), step=0.5)
            has_toefl = st.checkbox("I have a TOEFL score",
                                    value=profile.get("toefl") is not None)
            toefl = st.number_input("TOEFL iBT total", min_value=0, max_value=120,
                                    value=int(profile.get("toefl") or 0))
        with c2:
            gre = st.number_input("GRE (optional, 0 = not taken)",
                                  min_value=0, max_value=340,
                                  value=int(profile.get("gre") or 0))
            gmat = st.number_input("GMAT (optional, 0 = not taken)",
                                   min_value=0, max_value=800,
                                   value=int(profile.get("gmat") or 0))
            other_test = st.text_input("Other language test (optional)",
                                       value=profile.get("other_language_test") or "",
                                       placeholder="PTE 68, Duolingo 120")
        work = st.number_input("Work experience (years)", min_value=0.0, max_value=50.0,
                               value=_num(profile.get("work_experience_years")), step=0.5)
        research = st.text_area("Research experience (optional)",
                                value=profile.get("research_experience") or "",
                                placeholder="Final-year thesis on federated learning; one workshop paper…",
                                height=90)

        if st.form_submit_button("Save language & qualifications", type="primary"):
            try:
                api.put_profile({
                    "ielts": ielts if has_ielts and ielts > 0 else None,
                    "toefl": toefl if has_toefl and toefl > 0 else None,
                    "gre": gre or None, "gmat": gmat or None,
                    "other_language_test": other_test.strip() or None,
                    "work_experience_years": work,
                    "research_experience": research.strip() or None,
                })
                st.success("Language and qualifications saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.markdown(
        '<p class="sp-muted">You do not need IELTS or GRE to search. Programmes with an English '
        'requirement are marked “needs confirmation” instead of being filtered out.</p>',
        unsafe_allow_html=True,
    )


def _step_preferences(api: Api, prefs: dict) -> None:
    with st.form("prefs_form"):
        c1, c2 = st.columns(2)
        with c1:
            desired_degree = st.selectbox(
                "Desired degree", TARGET_DEGREES,
                index=TARGET_DEGREES.index(prefs["desired_degree"])
                if prefs.get("desired_degree") in TARGET_DEGREES else 0)
            desired_field = st.text_input("Preferred field of study",
                                          value=prefs.get("desired_field") or "",
                                          placeholder="Computer Science")
            intake = st.selectbox("Preferred intake", INTAKES,
                                  index=INTAKES.index(prefs["preferred_intake"])
                                  if prefs.get("preferred_intake") in INTAKES else 0)
        with c2:
            countries = st.multiselect("Preferred countries", COUNTRIES,
                                       default=[c for c in (prefs.get("preferred_countries") or [])
                                                if c in COUNTRIES])
            duration = st.number_input("Preferred programme duration (years, 0 = any)",
                                       min_value=0.0, max_value=6.0,
                                       value=_num(prefs.get("program_duration_years")), step=0.5)
            mode = st.selectbox("Study mode", ["On-campus", "Online", "Hybrid"],
                                index=["On-campus", "Online", "Hybrid"].index(
                                    prefs.get("study_mode") or "On-campus"))

        if st.form_submit_button("Save study preferences", type="primary"):
            try:
                api.put_preferences({
                    "desired_degree": desired_degree,
                    "desired_field": desired_field.strip() or None,
                    "preferred_countries": countries,
                    "preferred_intake": intake,
                    "program_duration_years": duration or None,
                    "study_mode": mode,
                })
                st.success("Study preferences saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)


def _step_finance(api: Api, prefs: dict) -> None:
    with st.form("finance_form"):
        c1, c2 = st.columns(2)
        with c1:
            budget = st.number_input("Maximum annual tuition budget",
                                     min_value=0.0, max_value=200000.0,
                                     value=_num(prefs.get("tuition_budget_annual")), step=500.0)
            currency = st.selectbox(
                "Currency", CURRENCIES,
                index=CURRENCIES.index(prefs.get("currency"))
                if prefs.get("currency") in CURRENCIES else 0)
            living = st.number_input("Estimated annual living-expense budget",
                                     min_value=0.0, max_value=200000.0,
                                     value=_num(prefs.get("living_budget_annual")), step=500.0)
        with c2:
            scholarship = st.radio("Scholarship preference", SCHOLARSHIP_OPTS,
                                   index=SCHOLARSHIP_OPTS.index(prefs["scholarship_preference"])
                                   if prefs.get("scholarship_preference") in SCHOLARSHIP_OPTS else 3)
            needs = st.checkbox("I need funding to be able to study",
                                value=bool(prefs.get("needs_funding")))

        if st.form_submit_button("Save financial information", type="primary"):
            try:
                api.put_preferences({
                    "tuition_budget_annual": budget or None,
                    "currency": currency,
                    "living_budget_annual": living or None,
                    "scholarship_preference": scholarship,
                    "needs_funding": needs,
                })
                st.success("Financial information saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.markdown(
        '<p class="sp-muted">Living-expense estimates are indicative averages for the destination '
        'country and are clearly labelled as estimates in your results.</p>',
        unsafe_allow_html=True,
    )
