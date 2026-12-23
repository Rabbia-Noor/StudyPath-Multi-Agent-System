"""Find Universities — the search page: profile summary, optional instructions, filters."""
from __future__ import annotations

import streamlit as st

from app.frontend import session
from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui

# Restricted to the 3 supported countries in the UI
COUNTRIES = ["United Kingdom", "Germany", "Italy"]

SAMPLES = {
    "Germany + Italy, MS CS, €5,000": (
        "I have completed my BS Computer Science with a 3.5 CGPA. I want to pursue an MS in "
        "Computer Science in Germany or Italy. My budget is around €5,000 per year, and I prefer "
        "universities offering scholarships."
    ),
    "UK + Germany, AI / Data Science": (
        "I want a master's in Artificial Intelligence or Data Science in the United Kingdom "
        "or Germany. I prefer universities offering strong scholarships or affordable fees."
    ),
    "UK + Italy + Germany, MS CS": (
        "Looking for an MSc in Computer Science across the United Kingdom, Germany, and Italy. "
        "Please include scholarship options and verify all requirements from official pages."
    ),
}


def _detect_countries_from_text(text: str) -> list[str]:
    low = (text or "").lower()
    return [c for c in COUNTRIES if c.lower() in low]


def render(api: Api) -> None:
    ui.page_header("Find universities",
                   "StudyPath searches the programme catalog, checks your eligibility against each "
                   "one's published requirements and ranks the results.",
                   "Programme matching")

    try:
        bundle = api.get_profile()
        meta = api.catalog_meta()
    except ApiError as exc:
        st.error(exc.message)
        return

    profile = bundle.get("profile") or session.profile()
    prefs = bundle.get("preferences") or session.preferences()
    completion = bundle.get("completion") or session.completion()

    if not profile.get("cgpa") or not profile.get("major"):
        st.markdown(
            '<div class="sp-card" style="border-left:3px solid #b7791f">'
            '<b style="font-size:.92rem">Your profile is missing key academic details</b>'
            '<p style="font-size:.85rem;color:#475569;margin:.35rem 0 0">'
            'Add your degree, major and CGPA so eligibility can actually be checked. '
            'You can still search, but matches will show “needs confirmation”.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Complete profile", type="primary"):
            st.query_params["page"] = "profile"
            st.rerun()
        st.write("")

    st.markdown('<div class="sp-h2">What your search will use</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        ui.card(
            '<div class="sp-stat-label">Academic</div>'
            f'<div style="font-size:.87rem;font-weight:650">{ui.esc(profile.get("degree") or "—")} · '
            f'{ui.esc(profile.get("major") or "—")}</div>'
            f'<div class="sp-muted">CGPA {ui.esc(profile.get("cgpa") or "—")} / {ui.esc(profile.get("cgpa_scale") or 4)}'
            + (f' · IELTS {ui.esc(profile.get("ielts"))}' if profile.get("ielts") else " · no English score")
            + "</div>", tight=True)
    with c2:
        ui.card(
            '<div class="sp-stat-label">Preferences</div>'
            f'<div style="font-size:.87rem;font-weight:650">{ui.esc(prefs.get("desired_degree") or "—")} · '
            f'{ui.esc(prefs.get("desired_field") or "any field")}</div>'
            f'<div class="sp-muted">{ui.esc(", ".join(prefs.get("preferred_countries") or []) or "any country")}'
            f' · {ui.esc(prefs.get("preferred_intake") or "flexible")}</div>', tight=True)
    with c3:
        budget = prefs.get("tuition_budget_annual")
        ui.card(
            '<div class="sp-stat-label">Budget</div>'
            f'<div style="font-size:.87rem;font-weight:650">'
            f'{ui.money(budget, prefs.get("currency") or "EUR")} / year</div>'
            f'<div class="sp-muted">{ui.esc(prefs.get("scholarship_preference") or "")}</div>', tight=True)

    if completion.get("percent", 0) < 60:
        st.caption(f"Profile is {completion.get('percent', 0)}% complete — results improve with more detail.")

    st.markdown('<div class="sp-h2">Custom instructions <span class="sp-muted" style="font-weight:400">(optional)</span></div>',
                unsafe_allow_html=True)

    cols = st.columns([1, 1, 1])
    for col, (label, text) in zip(cols, SAMPLES.items()):
        with col:
            if st.button(f"Use sample: {label}", use_container_width=True, key=f"sample_{label}"):
                st.session_state["search_prompt"] = text
                st.rerun()

    default_prompt = st.session_state.get("search_prompt")
    if default_prompt is None:
        default_prompt = profile.get("custom_instructions") or ""

    prompt = st.text_area(
        "Describe your goals in your own words",
        value=default_prompt, height=130,
        placeholder=("e.g. I want to pursue an MS in Artificial Intelligence or Computer Science in "
                     "the United Kingdom, Germany, or Italy. I prefer universities with low tuition "
                     "fees and scholarship opportunities."),
        label_visibility="collapsed",
    )
    st.caption("Conflicts with your saved profile (for example a different budget) are detected and "
               "reported — your instructions take precedence for this search only.")

    with st.expander("Advanced filters (override your profile for this search only)"):
        f1, f2, f3, f4 = st.columns(4)
        with f1:
            all_countries = COUNTRIES
            override_countries = st.multiselect(
                "Countries", all_countries,
                default=[c for c in (prefs.get("preferred_countries") or []) if c in all_countries],
                key="ov_countries")
        with f2:
            levels = meta.get("degree_levels") or ["Masters"]
            override_degree = st.selectbox("Degree level", ["(use profile)"] + levels, key="ov_degree")
        with f3:
            fields = ["(use profile)"] + (meta.get("fields") or [
                "Computer Science", "Data Science", "Artificial Intelligence",
                "Electrical Engineering", "Business Administration",
            ])
            override_field = st.selectbox("Field", fields, key="ov_field")
        with f4:
            override_budget = st.number_input(
                "Max tuition (0 = use profile)", min_value=0.0, max_value=200000.0,
                value=0.0, step=500.0, key="ov_budget")
        g1, g2 = st.columns([1, 3])
        with g1:
            include_not_eligible = st.checkbox("Include programmes I am not eligible for",
                                               key="ov_not_eligible")
        with g2:
            limit = st.slider("Maximum results", 4, 23, 12, key="ov_limit")

    st.write("")
    left, right = st.columns([3, 1])
    with right:
        run = st.button("Find my universities →", type="primary", use_container_width=True)
    with left:
        st.caption(f"Catalog: {meta.get('programs')} programmes · {meta.get('universities')} universities · "
                   f"{len(meta.get('countries') or [])} countries · last verified "
                   f"{meta.get('last_verified')}")

    if run:
        payload = {
            "custom_instructions": prompt.strip() or None,
            "override_countries": override_countries or None,
            "override_budget": override_budget or None,
            "override_degree": None if override_degree == "(use profile)" else override_degree,
            "override_field": None if override_field == "(use profile)" else override_field,
            "include_not_eligible": include_not_eligible,
            "limit": limit,
        }
        with st.spinner("Agent researching official pages and matching your profile…"):
            try:
                result = api.search(payload)
                st.session_state["last_search"] = result
                st.query_params["page"] = "recommendations"
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)