"""Student profile — one page for everything StudyPath knows about you.

Four sections (academic, language & tests, study preferences, finances) plus an
optional free-form "custom instructions" box. A completion summary sits above
the forms; each section saves on its own so a half-filled profile is still a
valid profile.

The equivalent of Member 1's
    "student profile creation and editing / academic information management /
     study preferences / optional custom instructions / profile completion tracking"
"""
from __future__ import annotations

import streamlit as st

from app.frontend import session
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
STUDY_MODES = ["On-campus", "Online", "Hybrid"]

#: human labels for the `missing` keys the completion endpoint returns
FIELD_LABELS = {
    "degree": "Degree", "major": "Major", "cgpa": "CGPA", "graduation year": "Graduation year",
    "university name": "University", "ielts": "IELTS", "toefl": "TOEFL",
    "work experience years": "Work experience", "research experience": "Research experience",
    "desired degree": "Desired degree", "desired field": "Preferred field",
    "preferred countries": "Preferred countries", "preferred intake": "Preferred intake",
    "tuition budget annual": "Tuition budget", "currency": "Currency",
    "scholarship preference": "Scholarship preference",
    "living budget annual": "Living budget",
}
# the dashboard shows the same "missing" keys as pills — keep one label table
DASH_LABELS = {k.replace("_", " "): v for k, v in FIELD_LABELS.items()}
DASH_LABELS.update({k: v for k, v in FIELD_LABELS.items()})


def _num(value: float | None) -> float:
    return float(value) if value is not None else 0.0


def _flash(key: str, text: str) -> None:
    """Show a success note once, after the rerun that follows a save."""
    st.session_state[key] = text


def _show_flash(key: str) -> None:
    text = st.session_state.pop(key, None)
    if text:
        st.success(text)


# --------------------------------------------------------------------------- render
def render(api: Api) -> None:
    try:
        bundle = api.get_profile()
    except ApiError as exc:
        st.error(exc.message)
        return

    profile = bundle.get("profile") or {}
    prefs = bundle.get("preferences") or {}
    completion = bundle.get("completion") or {}

    name = profile.get("full_name") or "Your profile"
    ui.page_header(
        "My Profile",
        "Everything StudyPath uses to match you to programmes and check your eligibility. "
        "Edit any section at any time — rerunning matching never deletes your saved "
        "programmes or application progress.",
        f"Student · {name}",
    )

    _show_flash("profile_saved")

    _completion_summary(completion)

    # custom_instructions lives on the profile row, not in preferences -- keep it
    # in its own variable so the "Study preferences" tab can render both forms.
    tab_academic, tab_language, tab_prefs, tab_finance = st.tabs(
        ["Academic background", "Language & tests", "Study preferences", "Financial information"]
    )
    with tab_academic:
        _form_academic(api, profile)
    with tab_language:
        _form_language(api, profile)
    with tab_prefs:
        _form_preferences(api, prefs)
        _form_instructions(api, profile)
    with tab_finance:
        _form_finance(api, prefs)


# --------------------------------------------------------------------------- summary
def _completion_summary(completion: dict) -> None:
    percent = int(completion.get("percent") or 0)
    sections = completion.get("sections") or {}
    titles = completion.get("section_titles") or {}
    missing = completion.get("missing") or []
    mandatory = completion.get("mandatory_complete", False)

    tone = "green" if percent >= 80 else ""
    cols = st.columns([1.05, 2.2], gap="large")

    with cols[0]:
        st.markdown(
            '<div class="sp-stat">'
            '<div class="sp-stat-label">Profile completion</div>'
            f'<div class="sp-stat-value">{percent}%</div>'
            + ui.progress_bar(percent, tone)
            + f'<div class="sp-stat-hint">'
            f'{"Ready to run a search" if mandatory else "Fill the five required fields below"}'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    with cols[1]:
        rows = []
        for key, title in titles.items():
            value = int(sections.get(key) or 0)
            rows.append(
                '<div style="margin-bottom:.55rem">'
                f'<div style="display:flex;justify-content:space-between;font-size:.8rem;'
                f'color:var(--sp-ink-2);margin-bottom:.22rem">'
                f'<span>{ui.esc(title)}</span><b>{value}%</b></div>'
                + ui.progress_bar(value, "green" if value >= 80 else "")
                + "</div>"
            )
        ui.card("".join(rows), tight=True)

    if missing:
        st.markdown(
            '<p class="sp-muted" style="font-size:.82rem;margin-top:.2rem">'
            '<b>Still missing:</b> '
            + ui.esc(", ".join(FIELD_LABELS.get(m, m) for m in missing))
            + "</p>",
            unsafe_allow_html=True,
        )
    else:
        st.caption("Every section is complete — your matches will be at their most accurate.")


# --------------------------------------------------------------------------- forms
def _form_academic(api: Api, profile: dict) -> None:
    with st.form("academic_form"):
        c1, c2 = st.columns(2)
        with c1:
            degree = st.selectbox(
                "Degree", DEGREES,
                index=DEGREES.index(profile["degree"]) if profile.get("degree") in DEGREES else 0,
                key="p_degree",
            )
            major = st.text_input("Major / field of study", value=profile.get("major") or "",
                                  placeholder="Computer Science", key="p_major")
            university = st.text_input("University", value=profile.get("university_name") or "",
                                       placeholder="NUST, Islamabad", key="p_university")
        with c2:
            cgpa = st.number_input("CGPA / percentage", min_value=0.0, max_value=100.0,
                                   value=_num(profile.get("cgpa")), step=0.01, key="p_cgpa")
            scales = [4.0, 5.0, 10.0, 100.0]
            scale = st.selectbox(
                "Grading scale", scales,
                index=scales.index(profile["cgpa_scale"]) if profile.get("cgpa_scale") in scales else 0,
                format_func=lambda v: f"{v:g} scale", key="p_scale",
            )
            year = st.number_input("Graduation year (or expected)", min_value=1990, max_value=2040,
                                   value=int(profile.get("graduation_year") or 2026), key="p_year")
        spec = st.text_input("Relevant subjects / specialisation (optional)",
                             value=profile.get("specialization") or "",
                             placeholder="Machine learning, databases, algorithms",
                             key="p_spec")

        if st.form_submit_button("Save academic background", type="primary"):
            try:
                session.apply_profile_bundle(api.put_profile({
                    "degree": degree, "major": major.strip() or None,
                    "university_name": university.strip() or None,
                    "cgpa": cgpa or None, "cgpa_scale": scale,
                    "graduation_year": year, "specialization": spec.strip() or None,
                }))
                _flash("profile_saved", "Academic background saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.caption("Your CGPA is compared against each programme's published threshold after "
               "conversion to a 4.0 scale. The conversion is approximate and is labelled as "
               "such in the results.")


def _form_language(api: Api, profile: dict) -> None:
    with st.form("language_form"):
        c1, c2 = st.columns(2)
        with c1:
            has_ielts = st.checkbox("I have an IELTS score", value=profile.get("ielts") is not None,
                                    key="p_has_ielts")
            ielts = st.number_input("IELTS overall band", min_value=0.0, max_value=9.0,
                                    value=_num(profile.get("ielts")), step=0.5, key="p_ielts")
            has_toefl = st.checkbox("I have a TOEFL score", value=profile.get("toefl") is not None,
                                    key="p_has_toefl")
            toefl = st.number_input("TOEFL iBT total", min_value=0, max_value=120,
                                    value=int(profile.get("toefl") or 0), key="p_toefl")
        with c2:
            gre = st.number_input("GRE (optional, 0 = not taken)", min_value=0, max_value=340,
                                  value=int(profile.get("gre") or 0), key="p_gre")
            gmat = st.number_input("GMAT (optional, 0 = not taken)", min_value=0, max_value=800,
                                   value=int(profile.get("gmat") or 0), key="p_gmat")
            other_test = st.text_input("Other language test (optional)",
                                       value=profile.get("other_language_test") or "",
                                       placeholder="PTE 68, Duolingo 120", key="p_other_test")
        work = st.number_input("Work experience (years)", min_value=0.0, max_value=50.0,
                               value=_num(profile.get("work_experience_years")), step=0.5,
                               key="p_work")
        research = st.text_area("Research experience (optional)",
                                value=profile.get("research_experience") or "",
                                placeholder="Final-year thesis on federated learning; one workshop paper…",
                                height=90, key="p_research")

        if st.form_submit_button("Save language & tests", type="primary"):
            try:
                session.apply_profile_bundle(api.put_profile({
                    "ielts": ielts if has_ielts and ielts > 0 else None,
                    "toefl": toefl if has_toefl and toefl > 0 else None,
                    "gre": gre or None, "gmat": gmat or None,
                    "other_language_test": other_test.strip() or None,
                    "work_experience_years": work,
                    "research_experience": research.strip() or None,
                }))
                _flash("profile_saved", "Language and test scores saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.caption("You do not need IELTS or GRE to search. Programmes with an English requirement "
               "are marked “needs confirmation” instead of being filtered out.")


def _form_preferences(api: Api, prefs: dict) -> None:
    with st.form("prefs_form"):
        c1, c2 = st.columns(2)
        with c1:
            desired_degree = st.selectbox(
                "Desired degree", TARGET_DEGREES,
                index=TARGET_DEGREES.index(prefs["desired_degree"])
                if prefs.get("desired_degree") in TARGET_DEGREES else 0, key="p_target_degree")
            desired_field = st.text_input("Preferred field of study",
                                          value=prefs.get("desired_field") or "",
                                          placeholder="Computer Science", key="p_target_field")
            intake = st.selectbox("Preferred intake", INTAKES,
                                  index=INTAKES.index(prefs["preferred_intake"])
                                  if prefs.get("preferred_intake") in INTAKES else 0,
                                  key="p_intake")
        with c2:
            countries = st.multiselect(
                "Preferred countries", COUNTRIES,
                default=[c for c in (prefs.get("preferred_countries") or []) if c in COUNTRIES],
                key="p_countries",
            )
            duration = st.number_input("Preferred programme duration (years, 0 = any)",
                                       min_value=0.0, max_value=6.0,
                                       value=_num(prefs.get("program_duration_years")), step=0.5,
                                       key="p_duration")
            mode = st.selectbox("Study mode", STUDY_MODES,
                                index=STUDY_MODES.index(prefs.get("study_mode") or "On-campus")
                                if (prefs.get("study_mode") or "On-campus") in STUDY_MODES else 0,
                                key="p_mode")

        if st.form_submit_button("Save study preferences", type="primary"):
            try:
                session.apply_profile_bundle(api.put_preferences({
                    "desired_degree": desired_degree,
                    "desired_field": desired_field.strip() or None,
                    "preferred_countries": countries,
                    "preferred_intake": intake,
                    "program_duration_years": duration or None,
                    "study_mode": mode,
                }))
                _flash("profile_saved", "Study preferences saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)



def _form_instructions(api: Api, profile: dict) -> None:
    """Free-form notes the student wants used when matching and searching."""
    st.markdown('<div class="sp-h2" style="margin-top:1.4rem">Custom instructions '
                '<span class="sp-muted" style="font-weight:400">(optional)</span></div>',
                unsafe_allow_html=True)
    with st.form("instructions_form"):
        instructions = st.text_area(
            "Anything else StudyPath should know",
            value=profile.get("custom_instructions") or "",
            placeholder="e.g. I prefer public universities with low tuition. I would like to "
                        "apply for the Fall 2027 intake and I need scholarship opportunities.",
            height=110, label_visibility="collapsed", key="p_instructions",
        )
        st.caption("Tell us in your own words what the fields above do not capture. This is used "
                   "to interpret your goals when matching and is pre-filled into every search.")
        if st.form_submit_button("Save instructions", type="primary"):
            try:
                session.apply_profile_bundle(
                    api.put_profile({"custom_instructions": instructions.strip() or None}))
                _flash("profile_saved", "Custom instructions saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)


def _form_finance(api: Api, prefs: dict) -> None:
    with st.form("finance_form"):
        c1, c2 = st.columns(2)
        with c1:
            budget = st.number_input("Maximum annual tuition budget", min_value=0.0,
                                     max_value=200000.0, value=_num(prefs.get("tuition_budget_annual")),
                                     step=500.0, key="p_budget")
            currency = st.selectbox(
                "Currency", CURRENCIES,
                index=CURRENCIES.index(prefs["currency"]) if prefs.get("currency") in CURRENCIES else 0,
                key="p_currency")
            living = st.number_input("Estimated annual living-expense budget", min_value=0.0,
                                     max_value=200000.0,
                                     value=_num(prefs.get("living_budget_annual")), step=500.0,
                                     key="p_living")
        with c2:
            scholarship = st.radio(
                "Scholarship preference", SCHOLARSHIP_OPTS,
                index=SCHOLARSHIP_OPTS.index(prefs["scholarship_preference"])
                if prefs.get("scholarship_preference") in SCHOLARSHIP_OPTS else 3,
                key="p_scholarship")
            needs = st.checkbox("I need funding to be able to study",
                                value=bool(prefs.get("needs_funding")), key="p_needs_funding")

        if st.form_submit_button("Save financial information", type="primary"):
            try:
                session.apply_profile_bundle(api.put_preferences({
                    "tuition_budget_annual": budget or None,
                    "currency": currency,
                    "living_budget_annual": living or None,
                    "scholarship_preference": scholarship,
                    "needs_funding": needs,
                }))
                _flash("profile_saved", "Financial information saved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    st.caption("Living-expense estimates are indicative averages for the destination country "
               "and are clearly labelled as estimates in your results.")
