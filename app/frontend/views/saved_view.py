"""Saved universities — shortlist management and application-plan launcher."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def render(api: Api) -> None:
    ui.page_header("Saved universities",
                   "Your shortlist. Generating an application plan here creates an application plan for that "
                   "programme only — nothing runs automatically.",
                   "Shortlist")

    try:
        data = api.saved()
    except ApiError as exc:
        st.error(exc.message)
        return

    items = data.get("items") or []
    if not items:
        ui.empty_state("No saved programmes yet",
                       "Save programmes from My Recommendations to build your shortlist.", "❏")
        if st.button("View recommendations", type="primary"):
            st.query_params["page"] = "recommendations"
            st.rerun()
        return

    st.markdown(f'<div class="sp-h2">{len(items)} saved programme{"s" if len(items) != 1 else ""}</div>',
                unsafe_allow_html=True)

    for item in items:
        program = item["program"]
        program_id = program["id"]
        app_id = item.get("application_id")
        app_status = item.get("application_status")

        with st.container():
            st.markdown(ui.program_card_html(program, {"bucket": item.get("bucket_at_save")}), unsafe_allow_html=True)

            c1, c2, c3, c4, c5 = st.columns(5)
            with c1:
                if app_status:
                    st.markdown(ui.status_pill(app_status), unsafe_allow_html=True)
                else:
                    if st.button("Generate application plan", key=f"plan_{program_id}",
                                 type="primary", use_container_width=True):
                        try:
                            app_row = api.create_application(program_id)
                            api.generate_plan(app_row["id"])
                            st.session_state["active_application"] = app_row["id"]
                            st.query_params["page"] = "planner"
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)
            with c2:
                if app_status:
                    if st.button("Open planner", key=f"open_{program_id}", use_container_width=True):
                        st.session_state["active_application"] = app_id
                        st.query_params["page"] = "planner"
                        st.rerun()
            with c3:
                if st.button("Compare", key=f"cmp_{program_id}", use_container_width=True):
                    selected = set(st.session_state.get("compare_ids", []))
                    selected.add(program_id)
                    st.session_state["compare_ids"] = list(selected)[:3]
                    st.query_params["page"] = "compare"
                    st.rerun()
            with c4:
                if program.get("official_program_url"):
                    st.link_button("Official page ↗", program["official_program_url"], use_container_width=True)
            with c5:
                if st.button("Remove", key=f"rm_{program_id}", use_container_width=True):
                    try:
                        api.unsave(program_id)
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)

            with st.expander("Requirements & details"):
                detail = api.program_detail(program_id)
                st.markdown(ui.checks_html([
                    {"kind": r["kind"], "label": r["label"], "required": r.get("priority") == "mandatory",
                     "status": "unknown", "required_value": r.get("value") or (
                         str(r.get("numeric_value")) if r.get("numeric_value") else None)}
                    for r in detail.get("requirements", [])
                ]), unsafe_allow_html=True)
            st.markdown("<hr>", unsafe_allow_html=True)

