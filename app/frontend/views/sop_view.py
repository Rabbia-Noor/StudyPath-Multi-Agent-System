"""SOP & CV studio — programme-specific outlines and editable drafts."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def render(api: Api) -> None:
    ui.page_header("SOP & CV studio",
                   "Outlines are tailored to the programme you selected. Drafts use only the facts "
                   "you provide — nothing is invented.",
                   "Writing support")

    try:
        apps = api.applications()["items"]
    except ApiError as exc:
        st.error(exc.message)
        return

    if not apps:
        ui.empty_state("No application selected",
                       "Generate an application plan for a programme first, then build its SOP.", "✎")
        if st.button("Open saved universities", type="primary"):
            st.query_params["page"] = "saved"
            st.rerun()
        return

    options = {f'{i["program"]["name"]} — {i["program"]["university_name"]}': i["application"]["id"]
               for i in apps}
    labels = list(options.keys())
    active = st.session_state.get("active_application")
    default_index = next((i for i, l in enumerate(labels) if options[l] == active), 0)
    chosen = st.selectbox("Programme", labels, index=default_index)
    app_id = options[chosen]

    st.markdown('<div class="sp-h2">Tell the assistant about you</div>', unsafe_allow_html=True)
    st.caption("Only these facts will be used. Leave a field empty and a placeholder is inserted "
               "instead of an invented detail.")

    with st.form("sop_form"):
        c1, c2 = st.columns(2)
        with c1:
            motivation = st.text_area("Why this programme? (2–3 sentences)",
                                      placeholder="I want to work on robust machine learning systems…", height=90)
            projects_raw = st.text_area("Projects (one per line: title — description)",
                                        placeholder="RAG chatbot — built a retrieval system over 10k documents, 92% answer accuracy",
                                        height=120)
        with c2:
            achievements_raw = st.text_area("Achievements (one per line)",
                                            placeholder="Dean's Honour List 2024\nICPC regional finalist",
                                            height=90)
            career = st.text_area("Career goal", placeholder="Become an ML engineer working on…", height=120)

        submitted = st.form_submit_button("Generate outline & draft", type="primary")

    if submitted:
        projects = []
        for line in projects_raw.splitlines():
            if not line.strip():
                continue
            if "—" in line or " - " in line:
                sep = "—" if "—" in line else " - "
                title, desc = line.split(sep, 1)
                projects.append({"title": title.strip(), "description": desc.strip()})
            else:
                projects.append({"title": line.strip(), "description": ""})
        facts = {
            "motivation": motivation.strip() or None,
            "projects": projects,
            "achievements": [a.strip() for a in achievements_raw.splitlines() if a.strip()],
            "career_goal": career.strip() or None,
        }
        with st.spinner("Drafting your programme-specific outline…"):
            try:
                draft = api.sop_generate({"application_id": app_id, "facts": facts})
                st.session_state["active_sop"] = draft["id"]
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    # ---- existing drafts
    try:
        drafts = api.sop_drafts()
    except ApiError:
        drafts = []

    relevant = [d for d in drafts if d.get("application_id") == app_id]
    if not relevant:
        st.info("No draft for this programme yet — fill the form above to generate one.")
        return

    draft = relevant[0]
    st.markdown(
        f'<div class="sp-h2">Draft · {ui.esc(draft["title"])}</div>'
        f'<p class="sp-muted">Generator: {ui.esc(draft["generator"])}'
        + (" · approved" if draft.get("approved") else " · not approved yet") + "</p>",
        unsafe_allow_html=True,
    )

    # outline
    with st.expander("Programme-specific outline"):
        for i, section in enumerate(draft.get("outline") or [], start=1):
            st.markdown(
                f'<div class="sp-card sp-card-tight">'
                f'<b style="font-size:.88rem">{i}. {ui.esc(section["section"])}</b>'
                f'<div class="sp-muted">{ui.esc(section.get("purpose", ""))}</div>'
                f'<div style="margin-top:.3rem;font-size:.82rem;color:#475569">'
                f'Target ≈ {section.get("target_words", 0)} words</div>'
                + "".join(f'<div style="font-size:.82rem;color:#475569">· {ui.esc(p)}</div>'
                          for p in section.get("prompts", []))
                + "</div>", unsafe_allow_html=True,
            )

    edited = st.text_area("Your statement (edit freely)", value=draft.get("content") or "", height=520)
    c1, c2, c3 = st.columns([1, 1, 3])
    with c1:
        if st.button("Save draft", type="primary", use_container_width=True):
            try:
                api.sop_save(draft["id"], edited, False)
                st.success("Draft saved.")
            except ApiError as exc:
                st.error(exc.message)
    with c2:
        if st.button("Approve ✓", use_container_width=True):
            try:
                api.sop_save(draft["id"], edited, True)
                st.success("Draft approved.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)
    with c3:
        st.download_button("Download as .txt", data=edited,
                           file_name=f"SOP_{draft['id'][:8]}.txt", mime="text/plain")
