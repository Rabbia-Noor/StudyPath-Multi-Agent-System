"""Dashboard — the screen a student returns to."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def render(api: Api) -> None:
    try:
        data = api.dashboard()
    except ApiError as exc:
        st.error(exc.message)
        return

    user = data["user"]
    completion = data["completion"]
    pct = completion["percent"]

    st.markdown(
        f'<div class="sp-hero">'
        f'<div class="sp-eyebrow" style="color:#a5b4fc">Welcome back</div>'
        f'<h1>Hello, {ui.esc(user["full_name"].split()[0])}</h1>'
        f'<p>Your profile is <b>{pct}% complete</b>. '
        f'{"Run a search to see matched programmes." if not data.get("latest_run") else "Your latest recommendations are ready."}</p>'
        f'<div class="sp-hero-tags">'
        f'<span>{data["saved_count"]} saved programme{"s" if data["saved_count"] != 1 else ""}</span>'
        f'<span>{len(data["applications_by_status"]) and sum(data["applications_by_status"].values()) or 0} application{"s" if sum(data["applications_by_status"].values()) != 1 else ""}</span>'
        f'<span>{data["document_count"]} document{"s" if data["document_count"] != 1 else ""} uploaded</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    # ---- stat row
    cols = st.columns(4)
    with cols[0]:
        st.markdown(ui.stat("Profile completion", f"{pct}%",
                            f"{len(completion['missing'])} field(s) missing"), unsafe_allow_html=True)
    with cols[1]:
        st.markdown(ui.stat("Saved programmes", str(data["saved_count"]),
                            "Shortlisted from recommendations"), unsafe_allow_html=True)
    with cols[2]:
        active_apps = sum(v for k, v in data["applications_by_status"].items()
                          if k not in ("accepted", "rejected", "withdrawn"))
        st.markdown(ui.stat("Active applications", str(active_apps),
                            "In progress right now"), unsafe_allow_html=True)
    with cols[3]:
        st.markdown(ui.stat("Pending tasks", str(len(data["pending_tasks"])),
                            "From your application plans"), unsafe_allow_html=True)

    # ---- next step nudge
    st.markdown('<div class="sp-h2">Continue where you left off</div>', unsafe_allow_html=True)
    actions = []
    if pct < 100:
        actions.append(("◍", f"Finish your profile — {len(completion['missing'])} field(s) still missing",
                        "Complete profile", "profile"))
    if not data.get("latest_run"):
        actions.append(("◎", "Run your first university search",
                        "Find universities", "search"))
    if data.get("latest_run") and not data["saved_count"]:
        actions.append(("★", "Save two or three programmes from your recommendations",
                        "View recommendations", "recommendations"))
    if data["saved_count"] and not data["applications_by_status"]:
        actions.append(("▤", "Generate an application plan for a saved programme",
                        "Open saved universities", "saved"))
    if data["applications_by_status"] and data["pending_tasks"]:
        actions.append(("⏱", "Work through pending application tasks",
                        "Open planner", "planner"))
    if not actions:
        actions.append(("✎", "Every section is up to date — refine your SOP drafts next",
                        "Open SOP studio", "sop"))

    for icon, text, label, page in actions[:3]:
        c1, c2 = st.columns([5, 1])
        with c1:
            st.markdown(
                f'<div class="sp-card sp-card-tight" style="display:flex;gap:.7rem;align-items:center">'
                f'<div style="font-size:1.05rem;color:#4f46e5">{icon}</div>'
                f'<div style="font-size:.88rem;color:#0f172a">{ui.esc(text)}</div></div>',
                unsafe_allow_html=True,
            )
        with c2:
            st.write("")
            if st.button(label, key=f"nudge_{page}", use_container_width=True):
                st.query_params["page"] = page
                st.rerun()

    # ---- deadlines + tasks
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="sp-h2">Upcoming deadlines</div>', unsafe_allow_html=True)
        if not data["upcoming_deadlines"]:
            ui.empty_state("No deadlines yet",
                           "Generate an application plan for a saved programme to see deadlines here.",
                           "⏱")
        else:
            rows = []
            for item in data["upcoming_deadlines"]:
                days = item.get("days_left")
                tone = "red" if days is not None and days < 21 else "amber" if days is not None and days < 60 else "grey"
                label = f"{days} days" if days is not None and days >= 0 else "passed" if days is not None else "—"
                rows.append(
                    '<div class="sp-row">'
                    f'<div class="grow truncate" style="font-weight:600">{ui.esc(item["programme"])}</div>'
                    f'<div class="sp-muted" style="white-space:nowrap">{ui.esc(item["deadline"] or "")}</div>'
                    f'{ui.pill(label, tone)}'
                    "</div>"
                )
            ui.card("".join(rows))

    with right:
        st.markdown('<div class="sp-h2">Pending tasks</div>', unsafe_allow_html=True)
        if not data["pending_tasks"]:
            ui.empty_state("Nothing pending",
                           "Tasks appear here once you generate an application plan.", "▤")
        else:
            rows = []
            for task in data["pending_tasks"]:
                due = task.get("due_date")
                rows.append(
                    '<div class="sp-row">'
                    f'<div class="grow"><div style="font-weight:600">{ui.esc(task["title"])}</div>'
                    f'<div class="sp-muted truncate">{ui.esc(task["programme"])}</div></div>'
                    + (f'<div class="sp-muted" style="white-space:nowrap">{ui.esc(due)}</div>' if due else "")
                    + "</div>"
                )
            ui.card("".join(rows))
            if st.button("Open application planner", use_container_width=True):
                st.query_params["page"] = "planner"
                st.rerun()

    # ---- latest run + activity
    left, right = st.columns(2, gap="large")
    with left:
        st.markdown('<div class="sp-h2">Latest search</div>', unsafe_allow_html=True)
        run = data.get("latest_run")
        if not run:
            ui.empty_state("No search yet",
                           "Head to Find Universities to run Agent 1 against your profile.", "◎")
        else:
            body = (
                '<div class="sp-row"><div class="grow">Programmes returned</div>'
                f'<b>{run["returned"]}</b></div>'
                '<div class="sp-row"><div class="grow">Candidates considered</div>'
                f'<b>{run["candidates_considered"]}</b></div>'
                '<div class="sp-row"><div class="grow">Agent runtime</div>'
                f'<b>{run["duration_ms"]} ms</b></div>'
                '<div class="sp-row"><div class="grow">Field</div>'
                f'<b>{ui.esc(run.get("field") or "any")}</b></div>'
            )
            ui.card(body, tight=True)

    with right:
        st.markdown('<div class="sp-h2">Recent activity</div>', unsafe_allow_html=True)
        activity = data.get("recent_activity") or []
        if not activity:
            ui.empty_state("No activity yet", "Your agent runs and application updates appear here.", "◍")
        else:
            rows = []
            labels = {
                "research_completed": "Research agent finished",
                "application_plan_generated": "Application plan generated",
                "application_created": "Application created",
                "program_saved": "Programme saved",
                "document_uploaded": "Document uploaded",
            }
            for item in activity[:6]:
                rows.append(
                    '<div class="sp-row">'
                    f'<div class="grow truncate" style="font-weight:600">'
                    f'{ui.esc(labels.get(item["action"], item["action"]))}</div>'
                    f'<div class="sp-muted" style="white-space:nowrap">{ui.esc(item["actor"])}</div></div>'
                )
            ui.card("".join(rows), tight=True)
