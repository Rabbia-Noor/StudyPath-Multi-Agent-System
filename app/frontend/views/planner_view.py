"""Application planner — Agent 2 output: checklist, gaps, timeline and next steps."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui

TASK_ICONS = {"documents": "⎘", "test": "◈", "essay": "✎", "submission": "↥", "followup": "⟳",
              "general": "◆"}
TASK_STATUS = ["todo", "in_progress", "done"]


def render(api: Api) -> None:
    ui.page_header("Application planner",
                   "Programme-specific checklist, document gaps and a timeline back-planned from "
                   "the official deadline.",
                   "Agent 2 · Application planning")

    try:
        apps = api.applications()["items"]
    except ApiError as exc:
        st.error(exc.message)
        return

    if not apps:
        ui.empty_state("No application plan yet",
                       "Generate a plan from Saved Universities or My Recommendations first.", "⏱")
        if st.button("Open saved universities", type="primary"):
            st.query_params["page"] = "saved"
            st.rerun()
        return

    options = {f'{item["program"]["name"]} — {item["program"]["university_name"]}': item["application"]["id"]
               for item in apps}
    labels = list(options.keys())
    active = st.session_state.get("active_application")
    default_index = next((i for i, label in enumerate(labels) if options[label] == active), 0)
    chosen_label = st.selectbox("Select an application", labels, index=default_index)
    app_id = options[chosen_label]
    st.session_state["active_application"] = app_id

    try:
        detail = api.application_detail(app_id)
    except ApiError as exc:
        st.error(exc.message)
        return

    application = detail["application"]
    program = detail["program"]
    university = detail["university"]
    readiness = detail.get("readiness") or {}
    tasks = detail.get("tasks") or []
    checklist = detail.get("checklist") or []
    next_steps = detail.get("next_steps") or []

    st.markdown(ui.program_card_html(program), unsafe_allow_html=True)

    # ---- top stats
    cols = st.columns(4)
    cols[0].markdown(ui.stat("Status", ui.STATUS_META.get(application["status"], ("", application["status"]))[1]),
                     unsafe_allow_html=True)
    cols[1].markdown(ui.stat("Documents ready", f'{readiness.get("ready", 0)} / {readiness.get("required_total", 0)}',
                             f'{readiness.get("readiness_percent", 0)}% complete'), unsafe_allow_html=True)
    cols[2].markdown(ui.stat("Tasks done", f'{len([t for t in tasks if t["status"] == "done"])} / {len(tasks)}'),
                     unsafe_allow_html=True)
    cols[3].markdown(ui.stat("Deadline", application.get("deadline") or "Not published",
                             application.get("intake") or "Intake not set"), unsafe_allow_html=True)

    if st.button("Regenerate plan with Agent 2", key="regen"):
        with st.spinner("Agent 2 is rebuilding the checklist and timeline…"):
            try:
                api.generate_plan(app_id)
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)

    # ---- next steps
    if next_steps:
        st.markdown('<div class="sp-h2">What to do next</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="sp-card" style="border-left:3px solid #4f46e5">'
            + "".join(
                f'<div class="sp-row"><div style="color:#4f46e5;font-weight:800">{i}</div>'
                f'<div class="grow">{ui.esc(step)}</div></div>'
                for i, step in enumerate(next_steps, start=1)
            )
            + "</div>",
            unsafe_allow_html=True,
        )

    left, right = st.columns([1, 1], gap="large")

    # ---- checklist
    with left:
        st.markdown('<div class="sp-h2">Application checklist</div>', unsafe_allow_html=True)
        st.caption("Derived from this programme's published requirements, not a generic list.")
        if not checklist:
            st.info("No checklist yet — regenerate the plan.")
        else:
            for item in checklist:
                status = item["status"]
                tone = {"uploaded": "green", "not_applicable": "grey", "will_provide_later": "amber",
                        "needs_review": "amber", "missing": "red"}.get(status, "grey")
                label = {"uploaded": "Uploaded", "not_applicable": "Not applicable",
                         "will_provide_later": "Will provide later", "needs_review": "Needs review",
                         "missing": "Missing"}.get(status, status)
                c1, c2 = st.columns([3, 1.35])
                with c1:
                    st.markdown(
                        f'<div style="padding:.42rem 0"><div style="font-size:.86rem;font-weight:620;color:#0f172a">'
                        f'{ui.esc(item["label"])}'
                        + (' <span class="sp-pill red" style="font-size:.62rem">required</span>'
                           if item["required"] else ' <span class="sp-pill grey" style="font-size:.62rem">optional</span>')
                        + f'</div><div class="sp-muted">{ui.esc(item.get("note") or "")}</div></div>',
                        unsafe_allow_html=True,
                    )
                with c2:
                    new_status = st.selectbox(
                        "status", ["missing", "uploaded", "needs_review", "not_applicable", "will_provide_later"],
                        index=["missing", "uploaded", "needs_review", "not_applicable", "will_provide_later"].index(status)
                        if status in ["missing", "uploaded", "needs_review", "not_applicable", "will_provide_later"] else 0,
                        key=f"chk_{item['id']}", label_visibility="collapsed",
                    )
                    if new_status != status:
                        try:
                            api.update_checklist(item["id"], new_status)
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)

    # ---- timeline
    with right:
        st.markdown('<div class="sp-h2">Application timeline</div>', unsafe_allow_html=True)
        st.caption("Dates are calculated backwards from the published deadline. Verify on the official page.")
        if not tasks:
            st.info("No tasks yet — regenerate the plan.")
        for task in tasks:
            icon = TASK_ICONS.get(task.get("category", "general"), "◆")
            status = task.get("status", "todo")
            c1, c2 = st.columns([3, 1.2])
            with c1:
                strike = "text-decoration:line-through;color:#94a3b8" if status == "done" else "color:#0f172a"
                st.markdown(
                    f'<div style="padding:.42rem 0">'
                    f'<div style="font-size:.86rem;font-weight:620;{strike}">'
                    f'<span style="color:#4f46e5">{icon}</span> {ui.esc(task["title"])}</div>'
                    + (f'<div class="sp-muted">{ui.esc(task.get("description") or "")}</div>'
                       if task.get("description") else "")
                    + (f'<div class="sp-muted" style="margin-top:.15rem">Due {ui.esc(task["due_date"])}</div>'
                       if task.get("due_date") else "")
                    + "</div>",
                    unsafe_allow_html=True,
                )
            with c2:
                new_status = st.selectbox("task status", TASK_STATUS,
                                          index=TASK_STATUS.index(status) if status in TASK_STATUS else 0,
                                          key=f"task_{task['id']}", label_visibility="collapsed")
                if new_status != status:
                    try:
                        api.update_task(task["id"], status=new_status)
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)
