"""My Profile — everything StudyPath knows about the student, on one page.

Layout
------
1. Page header
2. Summary: completion ring, per-section bars, and what is still missing
3. Four step cards — Academic background, Language & tests, Study preferences,
   Finances — chosen with the pill bar. Every card has its own form and saves
   independently, so a half-finished profile is still a valid profile.
   Each form offers **Save** and **Save & continue**: the second stores the card
   and moves to the next one in the same click, so nothing typed is ever lost.
4. Custom instructions (optional free text used when matching), on the
   Study preferences card.
5. "Saved on your account": a read-back of what the database currently holds.

Field rules
-----------
``REQUIRED_FIELDS`` are the five inputs the matcher genuinely cannot work
without: degree, major, CGPA, desired degree, desired field. They are marked
with a ``*`` inside the form and counted above the cards. Everything else is
optional and labelled so.
"""
from __future__ import annotations

import streamlit as st

from app.frontend import session
from app.frontend.api_client import Api, ApiError
from app.frontend.components import charts, ui

# --------------------------------------------------------------------------- option lists
#: study destinations offered by the catalogue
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
SCALES = [4.0, 5.0, 10.0, 100.0]

#: the five inputs the matcher cannot work without
REQUIRED_FIELDS = ("degree", "major", "cgpa", "desired_degree", "desired_field")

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

#: step cards: (key, label, icon, subtitle)
STEPS = (
    ("academic", "Academic background", "◍", "Your degree, university and grades"),
    ("language", "Language & tests", "◐", "English score and experience"),
    ("preferences", "Study preferences", "◎", "What and where you want to study"),
    ("finance", "Financial information", "◈", "Budget and funding needs"),
)
STEP_KEYS = [key for key, *_rest in STEPS]


# --------------------------------------------------------------------------- helpers
def _num(value: float | None) -> float:
    return float(value) if value is not None else 0.0


def _flash(key: str, text: str) -> None:
    """Show a success note once, after the rerun that follows a save."""
    st.session_state[key] = text


def _show_flash(key: str) -> None:
    text = st.session_state.pop(key, None)
    if text:
        st.success(text)


def _set_step(key: str) -> None:
    st.session_state["profile_step"] = key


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

    name = profile.get("full_name") or session.display_name()
    ui.page_header(
        "My Profile",
        "Everything StudyPath uses to match you to programmes and check your eligibility. "
        "Each section saves on its own, and your answers are stored on your account so they "
        "are there next time you sign in.",
        f"Student · {name}",
    )

    _show_flash("profile_saved")

    step = st.session_state.get("profile_step", "academic")
    if step not in STEP_KEYS:
        step = "academic"

    _completion_summary(completion, profile, prefs)
    _step_bar(step)

    if step == "academic":
        _form_academic(api, profile)
    elif step == "language":
        _form_language(api, profile)
    elif step == "preferences":
        _form_preferences(api, prefs)
        _form_instructions(api, profile)
    else:
        _form_finance(api, prefs)

    _saved_recap(profile, prefs, completion)


# --------------------------------------------------------------------------- summary
def _completion_summary(completion: dict, profile: dict, prefs: dict) -> None:
    percent = int(completion.get("percent") or 0)
    sections = completion.get("sections") or {}
    titles = completion.get("section_titles") or {}
    missing = [str(m).replace("_", " ") for m in (completion.get("missing") or [])]
    mandatory = bool(completion.get("mandatory_complete"))

    cols = st.columns([1, 2.1], gap="large")

    with cols[0]:
        st.markdown(
            '<div class="sp-stat sp-stat-ring">'
            '<div class="sp-stat-label">Profile completion</div>'
            '<div class="sp-ring-row">'
            + charts.ring(percent, size=88, thickness=10)
            + '<div>'
            f'<div class="sp-stat-value">{percent}%</div>'
            f'<div class="sp-stat-hint">'
            f'{"Ready to search" if mandatory else "Starred fields still open"}'
            '</div></div></div>'
            + ui.progress_bar(percent, "green" if percent >= 80 else "")
            + "</div>",
            unsafe_allow_html=True,
        )

    with cols[1]:
        rows = []
        for key, title in titles.items():
            value = int(sections.get(key) or 0)
            rows.append(
                '<div style="margin-bottom:.6rem">'
                f'<div style="display:flex;justify-content:space-between;font-size:.8rem;'
                f'color:var(--sp-ink-2);margin-bottom:.24rem">'
                f'<span>{ui.esc(title)}</span><b>{value}%</b></div>'
                + ui.progress_bar(value, "green" if value >= 80 else "")
                + "</div>"
            )
        ui.card("".join(rows), tight=True)

    req_missing = [m for m in missing if m in REQUIRED_FIELDS]
    opt_missing = [m for m in missing if m not in REQUIRED_FIELDS]
    if req_missing:
        st.markdown(
            '<div class="sp-alert amber"><b>Required and still missing:</b> '
            + ui.esc(", ".join(FIELD_LABELS.get(m, m) for m in req_missing))
            + '</div>',
            unsafe_allow_html=True,
        )
    elif opt_missing:
        st.markdown(
            '<div class="sp-alert"><b>Optional extras you could add:</b> '
            + ui.esc(", ".join(FIELD_LABELS.get(m, m) for m in opt_missing))
            + '</div>',
            unsafe_allow_html=True,
        )
    else:
        st.caption("Every section is complete — your matches will be at their most accurate.")


def _step_bar(step: str) -> None:
    """Four pill buttons that switch cards; the active one is filled and underlined."""
    cols = st.columns(4, gap="small")
    for col, (key, label, icon, _sub) in zip(cols, STEPS):
        with col:
            st.button(
                f"{icon}  {label}",
                key=f"sp_step_{key}",
                use_container_width=True,
                type="primary" if key == step else "secondary",
                on_click=_set_step,
                args=(key,),
            )
    st.markdown(
        '<div class="sp-stepbar-foot">'
        f'<span class="sp-step-chip on">Step {STEP_KEYS.index(step) + 1} of {len(STEPS)}</span>'
        '<span class="sp-step-chip done">✓ every card saves on its own</span>'
        '<span class="sp-step-chip"><span class="star">*</span> required field</span>'
        '</div>',
        unsafe_allow_html=True,
    )


def _form_actions() -> tuple[bool, bool]:
    """The two submit buttons of a card, side by side: Save | Save & continue."""
    left, right = st.columns([1, 1.35], gap="small")
    with left:
        save = st.form_submit_button("Save", type="primary", use_container_width=True)
    with right:
        nxt = st.form_submit_button("Save & continue →", type="secondary",
                                    use_container_width=True)
    return save, nxt


def _after_save(message: str, step: str, next_step: str | None) -> None:
    """Common tail for every save: flash, then rerun on the current or next card."""
    _flash("profile_saved", message)
    if next_step:
        _set_step(next_step)
    st.rerun()


# --------------------------------------------------------------------------- card 1
def _form_academic(api: Api, profile: dict) -> None:
    with st.form("academic_form"):
        ui.form_head(
            "Academic background",
            "The qualification you hold or are completing. CGPA is compared against each "
            "programme's published threshold after conversion to a 4.0 scale.",
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            degree = st.selectbox(
                "Degree *", DEGREES,
                index=DEGREES.index(profile["degree"]) if profile.get("degree") in DEGREES else 0,
                key="p_degree", help="The qualification you already hold or will graduate from.",
            )
            major = st.text_input(
                "Major / field of study *", value=profile.get("major") or "",
                placeholder="Computer Science", key="p_major",
                help="The subject of your degree. Programmes are matched against it.",
            )
            university = st.text_input(
                "University (optional)", value=profile.get("university_name") or "",
                placeholder="NUST, Islamabad", key="p_university",
            )
        with c2:
            cgpa = st.number_input(
                "CGPA / percentage *", min_value=0.0, max_value=100.0,
                value=_num(profile.get("cgpa")), step=0.01, key="p_cgpa",
                help="Your cumulative grade point average, on the scale you pick next.",
            )
            scale = st.selectbox(
                "Grading scale", SCALES,
                index=SCALES.index(profile["cgpa_scale"]) if profile.get("cgpa_scale") in SCALES else 0,
                format_func=lambda v: f"{v:g} scale", key="p_scale",
                help="4.0 is most common. 5.0, 10.0 and 100 are converted for you.",
            )
            year = st.number_input(
                "Graduation year (or expected)", min_value=1990, max_value=2040,
                value=int(profile.get("graduation_year") or 2026), key="p_year",
            )
        spec = st.text_input(
            "Relevant subjects / specialisation (optional)",
            value=profile.get("specialization") or "",
            placeholder="Machine learning, databases, algorithms", key="p_spec",
            help="Coursework or topics you want the matcher to notice.",
        )

        save, nxt = _form_actions()
        if save or nxt:
            try:
                session.apply_profile_bundle(api.put_profile({
                    "degree": degree, "major": major.strip() or None,
                    "university_name": university.strip() or None,
                    "cgpa": cgpa or None, "cgpa_scale": scale,
                    "graduation_year": year, "specialization": spec.strip() or None,
                }))
                _after_save("Academic background saved.", "academic",
                            "language" if nxt else None)
            except ApiError as exc:
                st.error(exc.message)


# --------------------------------------------------------------------------- card 2
def _form_language(api: Api, profile: dict) -> None:
    with st.form("language_form"):
        ui.form_head(
            "Language & tests",
            "English-test scores and experience. None of these are mandatory to search — "
            "programmes with an English requirement are marked “needs confirmation” instead "
            "of being hidden.",
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            # "0 = not taken" instead of a checkbox: inside a form a checkbox
            # cannot enable/disable a sibling until the form is submitted.
            ielts = st.number_input(
                "IELTS overall band (0 = not taken)", min_value=0.0, max_value=9.0,
                value=_num(profile.get("ielts")), step=0.5, key="p_ielts",
                help="0.0–9.0, e.g. 6.5. Leave at 0 if you have not taken IELTS.",
            )
            toefl = st.number_input(
                "TOEFL iBT total (0 = not taken)", min_value=0, max_value=120,
                value=int(profile.get("toefl") or 0), key="p_toefl",
                help="0–120. Leave at 0 if you have not taken TOEFL.",
            )
        with c2:
            gre = st.number_input(
                "GRE (optional, 0 = not taken)", min_value=0, max_value=340,
                value=int(profile.get("gre") or 0), key="p_gre",
            )
            gmat = st.number_input(
                "GMAT (optional, 0 = not taken)", min_value=0, max_value=800,
                value=int(profile.get("gmat") or 0), key="p_gmat",
            )
            other_test = st.text_input(
                "Other language test (optional)", value=profile.get("other_language_test") or "",
                placeholder="PTE 68, Duolingo 120", key="p_other_test",
            )
        work = st.number_input(
            "Work experience (years)", min_value=0.0, max_value=50.0,
            value=_num(profile.get("work_experience_years")), step=0.5, key="p_work",
            help="Paid or internship experience relevant to the field.",
        )
        research = st.text_area(
            "Research experience (optional)", value=profile.get("research_experience") or "",
            placeholder="Final-year thesis on federated learning; one workshop paper…",
            height=90, key="p_research",
        )

        save, nxt = _form_actions()
        if save or nxt:
            try:
                session.apply_profile_bundle(api.put_profile({
                    "ielts": ielts if ielts > 0 else None,
                    "toefl": toefl if toefl > 0 else None,
                    "gre": gre or None, "gmat": gmat or None,
                    "other_language_test": other_test.strip() or None,
                    "work_experience_years": work,
                    "research_experience": research.strip() or None,
                }))
                _after_save("Language and test scores saved.", "language",
                            "preferences" if nxt else None)
            except ApiError as exc:
                st.error(exc.message)


# --------------------------------------------------------------------------- card 3
def _form_preferences(api: Api, prefs: dict) -> None:
    with st.form("prefs_form"):
        ui.form_head(
            "Study preferences",
            "What and where you want to study. Preferred countries narrow the search — "
            "leave them empty to consider every destination.",
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            desired_degree = st.selectbox(
                "Desired degree *", TARGET_DEGREES,
                index=TARGET_DEGREES.index(prefs["desired_degree"])
                if prefs.get("desired_degree") in TARGET_DEGREES else 0, key="p_target_degree",
            )
            desired_field = st.text_input(
                "Preferred field of study *", value=prefs.get("desired_field") or "",
                placeholder="Computer Science", key="p_target_field",
                help="The subject you want to apply for. Required for matching.",
            )
            duration = st.number_input(
                "Preferred programme duration (years, 0 = any)", min_value=0.0, max_value=6.0,
                value=_num(prefs.get("program_duration_years")), step=0.5, key="p_duration",
            )
        with c2:
            countries = st.multiselect(
                "Preferred countries", COUNTRIES,
                default=[c for c in (prefs.get("preferred_countries") or []) if c in COUNTRIES],
                key="p_countries", placeholder="Any country — or pick a few",
                help="Pick as many as you like. Search only considers these when set.",
            )
            intake = st.selectbox(
                "Preferred intake", INTAKES,
                index=INTAKES.index(prefs["preferred_intake"])
                if prefs.get("preferred_intake") in INTAKES else 0, key="p_intake",
            )
            mode = st.selectbox(
                "Study mode", STUDY_MODES,
                index=STUDY_MODES.index(prefs.get("study_mode") or "On-campus")
                if (prefs.get("study_mode") or "On-campus") in STUDY_MODES else 0, key="p_mode",
            )

        save, nxt = _form_actions()
        if save or nxt:
            try:
                # NB: do not write st.session_state["p_countries"] here. A widget
                # key cannot be reassigned after the widget exists in the same run
                # (StreamlitWidgetAlreadyInstantiatedError) and the save would fail.
                # The rerun below re-reads `prefs` from the database instead.
                session.apply_profile_bundle(api.put_preferences({
                    "desired_degree": desired_degree,
                    "desired_field": desired_field.strip() or None,
                    "preferred_countries": countries,
                    "preferred_intake": intake,
                    "program_duration_years": duration or None,
                    "study_mode": mode,
                }))
                _after_save("Study preferences saved.", "preferences",
                            "finance" if nxt else None)
            except ApiError as exc:
                st.error(exc.message)


def _form_instructions(api: Api, profile: dict) -> None:
    """Free-form notes the student wants used when matching and searching."""
    with st.form("instructions_form"):
        ui.form_head(
            "Custom instructions (optional)",
            "Tell us in your own words what the fields above do not capture. This is used to "
            "interpret your goals when matching and is pre-filled into every search.",
        )
        instructions = st.text_area(
            "Anything else StudyPath should know",
            value=profile.get("custom_instructions") or "",
            placeholder="e.g. I prefer public universities with low tuition. I would like to "
                        "apply for the Fall 2027 intake and I need scholarship opportunities.",
            height=110, label_visibility="collapsed", key="p_instructions",
        )
        if st.form_submit_button("Save instructions", type="primary"):
            try:
                session.apply_profile_bundle(
                    api.put_profile({"custom_instructions": instructions.strip() or None}))
                _after_save("Custom instructions saved.", "preferences", None)
            except ApiError as exc:
                st.error(exc.message)


# --------------------------------------------------------------------------- card 4
def _form_finance(api: Api, prefs: dict) -> None:
    with st.form("finance_form"):
        ui.form_head(
            "Financial information",
            "What you can afford per year. Budgets are compared with published tuition fees; "
            "your scholarship preference shapes the funding check.",
        )
        c1, c2 = st.columns(2, gap="large")
        with c1:
            budget = st.number_input(
                "Maximum annual tuition budget", min_value=0.0, max_value=200000.0,
                value=_num(prefs.get("tuition_budget_annual")), step=500.0, key="p_budget",
            )
            currency = st.selectbox(
                "Currency", CURRENCIES,
                index=CURRENCIES.index(prefs["currency"]) if prefs.get("currency") in CURRENCIES else 0,
                key="p_currency",
            )
            living = st.number_input(
                "Estimated annual living-expense budget", min_value=0.0, max_value=200000.0,
                value=_num(prefs.get("living_budget_annual")), step=500.0, key="p_living",
            )
        with c2:
            scholarship = st.radio(
                "Scholarship preference", SCHOLARSHIP_OPTS,
                index=SCHOLARSHIP_OPTS.index(prefs["scholarship_preference"])
                if prefs.get("scholarship_preference") in SCHOLARSHIP_OPTS else 3,
                key="p_scholarship",
            )
            needs = st.checkbox(
                "I need funding to be able to study", value=bool(prefs.get("needs_funding")),
                key="p_needs_funding",
            )
        st.caption("Living-expense estimates are indicative averages for the destination country "
                   "and are clearly labelled as estimates in your results.")

        if st.form_submit_button("Save financial information", type="primary"):
            try:
                session.apply_profile_bundle(api.put_preferences({
                    "tuition_budget_annual": budget or None,
                    "currency": currency,
                    "living_budget_annual": living or None,
                    "scholarship_preference": scholarship,
                    "needs_funding": needs,
                }))
                _after_save("Financial information saved.", "finance", None)
            except ApiError as exc:
                st.error(exc.message)


# --------------------------------------------------------------------------- recap
def _saved_recap(profile: dict, prefs: dict, completion: dict) -> None:
    """A quiet read-back of what the database holds, so the student can confirm it."""
    st.markdown('<div class="sp-h2" style="margin-top:1.8rem">Saved on your account</div>',
                unsafe_allow_html=True)
    st.caption("Read back from the database — this is exactly what search, matching and "
               "application planning use.")

    def _val(value) -> str:
        if value in (None, ""):
            return '<span class="sp-muted">—</span>'
        return f"<b>{ui.esc(value)}</b>"

    cgpa = profile.get("cgpa")
    scale = profile.get("cgpa_scale") or 4
    cgpa_text = f"{cgpa:g} / {scale:g}" if cgpa is not None else None
    countries = prefs.get("preferred_countries") or []
    budget = prefs.get("tuition_budget_annual")
    living = prefs.get("living_budget_annual")
    currency = prefs.get("currency") or "EUR"

    items = [
        ("Degree", _val(profile.get("degree"))),
        ("Major", _val(profile.get("major"))),
        ("CGPA", _val(cgpa_text)),
        ("University", _val(profile.get("university_name"))),
        ("IELTS", _val(profile.get("ielts"))),
        ("TOEFL", _val(profile.get("toefl"))),
        ("Desired degree", _val(prefs.get("desired_degree"))),
        ("Preferred field", _val(prefs.get("desired_field"))),
        ("Preferred countries", _val(", ".join(countries) if countries else None)),
        ("Preferred intake", _val(prefs.get("preferred_intake"))),
        ("Tuition budget", _val(ui.money(budget, currency) if budget else None)),
        ("Living budget", _val(ui.money(living, currency) if living else None)),
    ]
    cols = st.columns(2, gap="large")
    half = (len(items) + 1) // 2
    for col, chunk in zip(cols, (items[:half], items[half:])):
        with col:
            ui.card("".join(
                f'<div class="sp-recap-row"><span>{ui.esc(label)}</span>{value}</div>'
                for label, value in chunk
            ), tight=True)

    percent = int(completion.get("percent") or 0)
    st.caption(f"Completion {percent}% · saved to your account and reloaded on every sign-in, "
               "on any device.")
