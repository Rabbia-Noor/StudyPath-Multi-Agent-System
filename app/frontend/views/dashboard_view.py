"""Dashboard — the screen a student returns to.

Layout, top to bottom:
  1. hero: greeting + four headline numbers
  2. KPI tiles: completion, saved, active applications, pending tasks
  3. quick actions: four one-click jumps to the most useful screens
  4. two donuts: match mix (ambitious / target / safer) + eligibility mix
  5. profile completion bars + "still to fill in" chips
  6. application pipeline with readiness rings and days-to-deadline
  7. top matches, upcoming deadlines, pending tasks
  8. latest search + recent activity

Everything plotted is a real figure from `/api/dashboard` — no sample data.
"""
from __future__ import annotations

import streamlit as st

from app.frontend import session
from app.frontend.api_client import Api, ApiError
from app.frontend.components import charts, ui

#: friendly labels for the completion endpoint's raw "missing" keys
_FIELD_LABELS = {
    "toefl": "TOEFL", "ielts": "IELTS", "cgpa": "CGPA",
}

_ACTIVITY_LABELS = {
    "research_completed": "Search completed",
    "application_plan_generated": "Application plan generated",
    "application_created": "Application created",
    "program_saved": "Programme saved",
    "document_uploaded": "Document uploaded",
    "status_changed": "Application status updated",
    "profile_updated": "Profile updated",
}

_STATUS_TONE = {
    "shortlisted": "grey", "preparing_documents": "brand", "ready_to_apply": "amber",
    "submitted": "brand", "under_review": "amber", "interview": "amber",
    "accepted": "green", "rejected": "red", "withdrawn": "grey",
}


def _go(page: str) -> None:
    st.query_params["page"] = page
    st.rerun()


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


# --------------------------------------------------------------------------- render
def render(api: Api) -> None:
    try:
        data = api.dashboard()
    except ApiError as exc:
        st.error(exc.message)
        return

    # prefer the session copy (already refreshed from the database this render);
    # fall back to the dashboard payload if the session has not been hydrated
    user = session.user() or data["user"]
    completion = data["completion"]
    pct = int(completion.get("percent") or 0)
    stats = data.get("stats") or {}
    apps_total = sum((data.get("applications_by_status") or {}).values())
    active_apps = sum(v for k, v in (data.get("applications_by_status") or {}).items()
                      if k not in ("accepted", "rejected", "withdrawn"))
    first = (user.get("full_name") or "there").split()[0]

    _hero(first, pct, data, stats, active_apps, apps_total)
    _kpi_row(pct, data, completion, active_apps)
    _quick_actions()
    _chart_row(stats)
    _profile_row(completion, pct)
    _pipeline(stats)
    _matches_deadlines_tasks(stats, data)
    _search_and_activity(data)


# --------------------------------------------------------------------------- hero
def _hero(first: str, pct: int, data: dict, stats: dict, active_apps: int, apps_total: int) -> None:
    run = data.get("latest_run")
    if run:
        line = (f"Your profile is <b>{pct}% complete</b>. Your latest search matched "
                f"<b>{stats.get('recommendations_total', 0)} programmes</b> — "
                f"you have {_plural(active_apps, 'active application')} in progress.")
    elif pct < 60:
        line = (f"Your profile is <b>{pct}% complete</b>. Add your degree, CGPA and "
                "preferred field to unlock matched programmes.")
    else:
        line = (f"Your profile is <b>{pct}% complete</b>. Run your first search to see "
                "programmes ranked ambitious, target and safer for you.")

    st.markdown(
        '<div class="sp-hero sp-dash-hero">'
        '<div class="sp-eyebrow">Welcome back</div>'
        f'<h1>Hello, {ui.esc(first)}</h1>'
        f'<p>{line}</p>'
        '<div class="sp-hero-stats">'
        f'<div class="sp-hero-stat"><b>{pct}%</b><span>Profile</span></div>'
        f'<div class="sp-hero-stat"><b>{data["saved_count"]}</b><span>Saved</span></div>'
        f'<div class="sp-hero-stat"><b>{apps_total}</b><span>Applications</span></div>'
        f'<div class="sp-hero-stat"><b>{data.get("document_count", 0)}</b><span>Documents</span></div>'
        '</div></div>',
        unsafe_allow_html=True,
    )


# --------------------------------------------------------------------------- kpi tiles
def _kpi_row(pct: int, data: dict, completion: dict, active_apps: int) -> None:
    stats = data.get("stats") or {}
    tasks_total = int(stats.get("tasks_total") or 0)
    tasks_done = int(stats.get("tasks_done") or 0)
    tasks_pending = len(data.get("pending_tasks") or [])
    latest = data.get("latest_run")

    cols = st.columns(4)
    tiles = [
        charts.tile("Profile completion", f"{pct}%",
                    f"{_plural(len(completion.get('missing') or []), 'field')} still missing"
                    if completion.get("missing") else "Every section complete",
                    icon="◍", accent="brand", pct=pct),
        charts.tile("Saved programmes", str(data["saved_count"]),
                    f"Across {_plural(len(stats.get('saved_countries') or []), 'country')}"
                    if stats.get("saved_countries") else "Shortlist from your matches",
                    icon="★", accent="sage",
                    pct=(data["saved_count"] / max(stats.get("recommendations_total") or 0, 1)) * 100),
        charts.tile("Top match score",
                    f"{stats['top_matches'][0]['score']:.0f}" if stats.get("top_matches") else "—",
                    (stats["top_matches"][0]["programme"] if stats.get("top_matches")
                     else "Run a search to see matches")[:38],
                    icon="◎", accent="green",
                    pct=(stats["top_matches"][0]["score"] if stats.get("top_matches") else 0)),
        charts.tile("Pending tasks", str(tasks_pending),
                    f"{tasks_done} of {tasks_total} done" if tasks_total else "No plan yet",
                    icon="▤", accent="amber",
                    pct=(100 * tasks_done / tasks_total) if tasks_total else 0),
    ]
    for col, html in zip(cols, tiles):
        with col:
            st.markdown(html, unsafe_allow_html=True)


# --------------------------------------------------------------------------- quick actions
def _quick_actions() -> None:
    """Four one-click jumps. Plain <a href> would reload the page and lose the
    logged-in session, so each tile is a real Streamlit button styled by CSS."""
    st.markdown('<div class="sp-h2">Jump back in</div>', unsafe_allow_html=True)
    links = [
        ("◎", "Find universities", "search"),
        ("◍", "Complete profile", "profile"),
        ("▤", "Application planner", "planner"),
        ("✎", "SOP & CV studio", "sop"),
    ]
    for col, (icon, label, page) in zip(st.columns(4), links):
        with col:
            st.button(f"{icon}  {label}", key=f"dash_qa_{page}",
                      use_container_width=True, on_click=_go, args=(page,))


# --------------------------------------------------------------------------- donut row
def _chart_row(stats: dict) -> None:
    buckets = stats.get("match_buckets") or {}
    elig = stats.get("eligibility") or {}
    recs_total = int(stats.get("recommendations_total") or 0)

    left, right = st.columns(2, gap="large")

    with left:
        st.markdown('<div class="sp-h2">Match mix</div>', unsafe_allow_html=True)
        if recs_total == 0:
            ui.empty_state("No matches yet", "Run a search from Find Universities to see how "
                           "your matches split between ambitious, target and safer.", "◎")
        else:
            donut = charts.donut(
                [
                    ("Ambitious", buckets.get("ambitious", 0), charts.TONE["brand"]),
                    ("Target", buckets.get("target", 0), charts.TONE["sage"]),
                    ("Safer", buckets.get("safer", 0), charts.TONE["green"]),
                ],
                center_value=str(recs_total),
                center_label="Matches",
            )
            ui.card(donut, tight=True)

    with right:
        st.markdown('<div class="sp-h2">Eligibility check</div>', unsafe_allow_html=True)
        if recs_total == 0:
            ui.empty_state("No eligibility checks yet", "Once you run a search, every programme "
                           "is tested against your CGPA, degree background and test scores.", "◐")
        else:
            ok = elig.get("eligible", 0)
            maybe = elig.get("potentially_eligible", 0)
            no = elig.get("not_eligible", 0)
            donut = charts.donut(
                [
                    ("Eligible", ok, charts.TONE["green"]),
                    ("Needs confirmation", maybe, charts.TONE["amber"]),
                    ("Not eligible", no, charts.TONE["red"]),
                ],
                center_value=f"{round(100 * ok / recs_total)}%" if recs_total else "—",
                center_label="Eligible",
            )
            extra = ""
            if stats.get("scholarship_matches"):
                extra = (f'<p class="sp-muted" style="margin:.7rem 0 0">'
                         f'<b>{stats["scholarship_matches"]}</b> scholarship matches across '
                         f'your programmes.</p>')
            ui.card(donut + extra, tight=True)


# --------------------------------------------------------------------------- profile row
def _profile_row(completion: dict, pct: int) -> None:
    left, right = st.columns([1.5, 1], gap="large")

    with left:
        st.markdown('<div class="sp-h2">Profile completion</div>', unsafe_allow_html=True)
        sections = completion.get("sections") or {}
        titles = completion.get("section_titles") or {}
        if titles:
            rows = [{
                "label": title,
                "value": sections.get(key, 0),
                "display": f"{int(sections.get(key, 0))}%",
                "tone": "green" if int(sections.get(key, 0)) >= 80 else "brand",
            } for key, title in titles.items()]
            ui.card(charts.hbars(rows, max_value=100), tight=True)
        else:
            ui.card(ui.progress_bar(pct, "green" if pct >= 80 else ""), tight=True)

    with right:
        st.markdown('<div class="sp-h2">Still to fill in</div>', unsafe_allow_html=True)
        missing = completion.get("missing") or []
        if missing:
            chips = " ".join(
                ui.pill(_FIELD_LABELS.get(m, m.replace("_", " ").capitalize()), "amber")
                for m in missing
            )
            ui.card(f'<div style="line-height:2.1">{chips}</div>', tight=True)
        else:
            ui.card(
                f'<div class="sp-row"><div class="grow">Profile complete</div>'
                f'{ui.pill("100%", "green")}</div>',
                tight=True,
            )
        if st.button("Edit my profile", key="dash_edit_profile", use_container_width=True):
            _go("profile")


# --------------------------------------------------------------------------- pipeline
def _pipeline(stats: dict) -> None:
    pipeline = stats.get("pipeline") or []
    st.markdown('<div class="sp-h2">Application pipeline</div>', unsafe_allow_html=True)

    if not pipeline:
        ui.empty_state("No applications yet",
                       "Save a programme and generate an application plan to see its "
                       "readiness, checklist and deadline here.", "▤")
        if st.button("Open saved universities", key="dash_open_saved", use_container_width=True):
            _go("saved")
        return

    rows = []
    for row in pipeline:
        days = None
        deadline = row.get("deadline")
        if deadline:
            try:
                from datetime import date, datetime
                days = (datetime.strptime(deadline[:10], "%Y-%m-%d").date() - date.today()).days
            except ValueError:
                deadline = None
        if days is None:
            day_pill = ui.pill("No deadline", "grey")
        elif days < 0:
            day_pill = ui.pill("Passed", "red")
        elif days <= 21:
            day_pill = ui.pill(f"{days} days left", "red")
        elif days <= 60:
            day_pill = ui.pill(f"{days} days left", "amber")
        else:
            day_pill = ui.pill(f"{days} days left", "grey")

        docs_total = row.get("docs_total") or 0
        docs_ready = row.get("docs_ready") or 0
        docs_pill = ui.pill(f"{docs_ready}/{docs_total} documents",
                            "brand" if docs_ready >= docs_total else "grey")
        if row.get("tasks_total"):
            tasks_pill = ui.pill(f"{row.get('tasks_done')}/{row.get('tasks_total')} tasks", "grey")
        else:
            tasks_pill = ui.pill("No task plan yet", "grey")
        rows.append(
            '<div class="sp-pipe">'
            + charts.ring(row.get("readiness") or 0, label="ready", size=62)
            + '<div class="sp-pipe-body">'
            f'<p class="sp-pipe-title">{ui.esc(row.get("programme"))}</p>'
            f'<p class="sp-pipe-sub">{ui.esc(row.get("university") or "")}'
            + (f' · {ui.esc(row.get("country"))}' if row.get("country") else "")
            + (f' · {ui.esc(row.get("intake"))}' if row.get("intake") else "")
            + '</p>'
            '<div class="sp-pipe-meta">'
            + ui.status_pill(row.get("status") or "shortlisted")
            + docs_pill
            + tasks_pill
            + '</div></div>'
            '<div class="sp-pipe-side">' + day_pill
            + (f'<span class="sp-pipe-days">{ui.esc(deadline)}</span>' if deadline else "")
            + '</div></div>'
        )
    ui.card("".join(rows))
    if st.button("Open application planner", key="dash_open_planner"):
        _go("planner")


# --------------------------------------------------------------------------- matches / deadlines / tasks
def _matches_deadlines_tasks(stats: dict, data: dict) -> None:
    left, right = st.columns(2, gap="large")

    with left:
        st.markdown('<div class="sp-h2">Top matches</div>', unsafe_allow_html=True)
        matches = stats.get("top_matches") or []
        if not matches:
            ui.empty_state("No matches yet",
                           "Run a search to see your strongest-fitting programmes ranked by score.", "◎")
        else:
            rows = [{
                "label": f"{m['programme']} — {m['university']}" if m.get("university") else m["programme"],
                "value": m.get("score") or 0,
                "display": f"{m.get('score') or 0:.0f}/100",
                "sub": (m.get("country") or "") + (
                    f" · {m.get('bucket', '').capitalize()}" if m.get("bucket") else ""),
                "tone": "green" if m.get("eligibility") == "eligible" else "sage",
            } for m in matches[:5]]
            ui.card(charts.hbars(rows, max_value=100), tight=True)
            if st.button("See all recommendations", key="dash_open_recs"):
                _go("recommendations")

    with right:
        st.markdown('<div class="sp-h2">Upcoming deadlines</div>', unsafe_allow_html=True)
        if not data["upcoming_deadlines"]:
            ui.empty_state("No deadlines yet",
                           "Generate an application plan for a saved programme to see deadlines here.",
                           "⏱")
        else:
            rows = []
            for item in data["upcoming_deadlines"]:
                days = item.get("days_left")
                tone = ("red" if days is not None and days < 21
                        else "amber" if days is not None and days < 60 else "grey")
                label = (f"{days} days" if days is not None and days >= 0
                         else "passed" if days is not None else "—")
                rows.append(
                    '<div class="sp-row">'
                    f'<div class="grow truncate" style="font-weight:600">{ui.esc(item["programme"])}</div>'
                    f'<div class="sp-muted" style="white-space:nowrap">{ui.esc(item["deadline"] or "")}</div>'
                    f'{ui.pill(label, tone)}</div>'
                )
            ui.card("".join(rows))

    st.markdown('<div class="sp-h2">Pending tasks</div>', unsafe_allow_html=True)
    if not data["pending_tasks"]:
        ui.empty_state("Nothing pending",
                       "Tasks appear here once you generate an application plan.", "▤")
    else:
        rows = []
        for task in data["pending_tasks"]:
            due = task.get("due_date")
            category = (task.get("category") or "general").replace("_", " ")
            rows.append(
                '<div class="sp-row">'
                f'<div class="grow"><div style="font-weight:600">{ui.esc(task["title"])}</div>'
                f'<div class="sp-muted truncate">{ui.esc(task["programme"])}</div></div>'
                f'{ui.pill(category, "grey")}'
                + (f'<div class="sp-muted" style="white-space:nowrap;min-width:74px;text-align:right">'
                   f'{ui.esc(due)}</div>' if due else "")
                + '</div>'
            )
        ui.card("".join(rows))
        if st.button("Open application planner", key="dash_planner_btn", use_container_width=True):
            _go("planner")


# --------------------------------------------------------------------------- search + activity
def _search_and_activity(data: dict) -> None:
    left, right = st.columns([1.15, 1], gap="large")

    with left:
        st.markdown('<div class="sp-h2">Latest search</div>', unsafe_allow_html=True)
        run = data.get("latest_run")
        if not run:
            ui.empty_state("No search yet",
                           "Head to Find Universities to see programmes that match your profile.", "◎")
        else:
            body = (
                '<div class="sp-row"><div class="grow">Programmes returned</div>'
                f'<b>{run["returned"]}</b></div>'
                '<div class="sp-row"><div class="grow">Candidates considered</div>'
                f'<b>{run["candidates_considered"]}</b></div>'
                '<div class="sp-row"><div class="grow">Search time</div>'
                f'<b>{run["duration_ms"]} ms</b></div>'
                '<div class="sp-row"><div class="grow">Field</div>'
                f'<b>{ui.esc(run.get("field") or "any")}</b></div>'
            )
            ui.card(body, tight=True)

    with right:
        st.markdown('<div class="sp-h2">Recent activity</div>', unsafe_allow_html=True)
        activity = data.get("recent_activity") or []
        if not activity:
            ui.empty_state("No activity yet",
                           "Your searches and application updates appear here.", "◍")
        else:
            items = []
            for item in activity[:6]:
                label = _ACTIVITY_LABELS.get(item["action"], item["action"].replace("_", " ").capitalize())
                at = (item.get("at") or "")[:16].replace("T", " ")
                items.append(
                    '<li>'
                    f'<div class="sp-feed-title">{ui.esc(label)}</div>'
                    f'<div class="sp-feed-meta">{ui.esc(item.get("actor") or "")}'
                    + (f' · {ui.esc(at)}' if at else "")
                    + '</div></li>'
                )
            ui.card(f'<ul class="sp-feed">{"".join(items)}</ul>', tight=True)
