"""My Applications — track each application's status independently."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui

STATUSES = ["shortlisted", "preparing_documents", "ready_to_apply", "submitted",
            "under_review", "interview", "accepted", "rejected", "withdrawn"]


def render(api: Api) -> None:
    ui.page_header("My applications",
                   "Each programme has its own application journey. A student applying to five "
                   "universities tracks five independent applications.",
                   "Application tracker")

    try:
        data = api.applications()
    except ApiError as exc:
        st.error(exc.message)
        return

    items = data.get("items") or []
    if not items:
        ui.empty_state("No applications yet",
                       "Save a programme and click Generate application plan, or start from My "
                       "Recommendations.", "▤")
        if st.button("Find universities", type="primary"):
            st.query_params["page"] = "search"
            st.rerun()
        return

    # status overview
    counts: dict[str, int] = {}
    for item in items:
        counts[item["application"]["status"]] = counts.get(item["application"]["status"], 0) + 1
    cols = st.columns(min(4, max(1, len(counts))))
    for col, (status, count) in zip(cols, sorted(counts.items())):
        with col:
            st.markdown(ui.stat(ui.STATUS_META.get(status, ("", status))[1], str(count)), unsafe_allow_html=True)

    st.write("")
    for item in items:
        app_row = item["application"]
        program = item["program"]
        readiness = item["readiness_percent"]
        app_id = app_row["id"]

        with st.container():
            st.markdown(ui.program_card_html(program), unsafe_allow_html=True)
            c1, c2, c3 = st.columns([1.2, 1.6, 1.2])
            with c1:
                st.markdown(ui.status_pill(app_row["status"]), unsafe_allow_html=True)
                st.markdown(f'<div class="sp-muted" style="margin-top:.35rem">'
                            f'Deadline: {ui.esc(app_row.get("deadline") or "not published")}</div>',
                            unsafe_allow_html=True)
            with c2:
                st.markdown(
                    f'<div class="sp-stat-label">Document readiness</div>'
                    f'<div style="font-size:.85rem;font-weight:650">{item["documents_ready"]} of '
                    f'{item["documents_required"]} required ready</div>'
                    + ui.progress_bar(readiness, "green" if readiness == 100 else ""),
                    unsafe_allow_html=True,
                )
                st.markdown(
                    f'<div class="sp-muted" style="margin-top:.4rem">Tasks: {item["tasks_done"]} of '
                    f'{item["tasks_total"]} complete</div>', unsafe_allow_html=True)
            with c3:
                if st.button("Open planner", key=f"planner_{app_id}", type="primary", use_container_width=True):
                    st.session_state["active_application"] = app_id
                    st.query_params["page"] = "planner"
                    st.rerun()
                new_status = st.selectbox("Update status", STATUSES,
                                          index=STATUSES.index(app_row["status"]),
                                          key=f"status_{app_id}", label_visibility="collapsed")
                if new_status != app_row["status"]:
                    try:
                        api.set_status(app_id, new_status)
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)
            st.markdown("<hr>", unsafe_allow_html=True)
