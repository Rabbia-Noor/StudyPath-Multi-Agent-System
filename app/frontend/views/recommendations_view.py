"""My Recommendations — Agent 1 results with eligibility, scoring and sources."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def _get_results(api: Api) -> dict | None:
    result = st.session_state.get("last_search")
    if result:
        return result
    try:
        return api.latest_run()
    except ApiError:
        return None


def render(api: Api) -> None:
    ui.page_header("My recommendations",
                   "Ranked by a transparent scoring model. Mandatory eligibility is checked before "
                   "ranking — a high country score can never outweigh a failed requirement.",
                   "Agent 1 · Results")

    result = _get_results(api)
    if not result:
        ui.empty_state("No recommendations yet",
                       "Run a search from Find Universities and Agent 1 will populate this page.", "◎")
        if st.button("Find universities", type="primary"):
            st.query_params["page"] = "search"
            st.rerun()
        return

    recs = result.get("recommendations") or []
    intent = result.get("intent") or {}
    counts = result.get("counts") or {}
    trace = result.get("trace") or []

    # ---- run summary
    top = st.columns(5)
    top[0].markdown(ui.stat("Recommendations", str(len(recs)), f"{result.get('candidates_considered', 0)} candidates considered"), unsafe_allow_html=True)
    top[1].markdown(ui.stat("Safer", str(counts.get("safer", 0)), "You comfortably meet requirements"), unsafe_allow_html=True)
    top[2].markdown(ui.stat("Target", str(counts.get("target", 0)), "Good match, some competition"), unsafe_allow_html=True)
    top[3].markdown(ui.stat("Ambitious", str(counts.get("ambitious", 0)), "Reach options"), unsafe_allow_html=True)
    top[4].markdown(ui.stat("Agent runtime", f"{result.get('duration_ms', 0)} ms", "End-to-end pipeline"), unsafe_allow_html=True)

    # ---- notes + conflicts
    notes = result.get("notes") or []
    conflicts = (intent.get("conflicts") or [])
    if conflicts:
        with st.expander(f"⚠ {len(conflicts)} conflict(s) between your profile and instructions", expanded=True):
            for conflict in conflicts:
                st.markdown(
                    f'**{conflict.get("field", "").replace("_", " ").title()}** — '
                    f'{conflict.get("message", "")} '
                    f'*Profile: {conflict.get("profile_value")} · Instructions: {conflict.get("prompt_value")}*'
                )
    if notes:
        with st.expander("How this search was interpreted", expanded=False):
            for note in notes:
                st.markdown(f"- {note}")
            eff = intent.get("effective_preferences") or {}
            if eff:
                st.json({k: eff[k] for k in ("preferred_countries", "desired_degree", "desired_field",
                                             "tuition_budget_annual", "currency", "scholarship_preference")
                         if k in eff})
    if trace:
        with st.expander("Agent pipeline trace"):
            for step in trace:
                detail = {k: v for k, v in step.items() if k not in ("node", "ms", "at")}
                st.markdown(
                    f'<div class="sp-row"><div class="grow sp-mono">{ui.esc(step.get("node"))}</div>'
                    f'{ui.pill(str(step.get("ms", 0)) + " ms", "brand")}'
                    f'<span class="sp-muted sp-mono">{ui.esc(detail) if detail else ""}</span></div>',
                    unsafe_allow_html=True,
                )

    if not recs:
        ui.empty_state("No programmes matched",
                       "Try widening your countries, degree level or budget in Advanced filters.", "◎")
        return

    # ---- filters
    f1, f2, f3 = st.columns([1, 1, 2])
    with f1:
        bucket_filter = st.selectbox("Show", ["All", "Safer", "Target", "Ambitious", "Eligible only"])
    with f2:
        sort_by = st.selectbox("Sort by", ["Match score", "Tuition (low to high)", "Deadline"])
    with f3:
        search_text = st.text_input("Search programmes, universities, countries", placeholder="e.g. Germany, Data Science")

    shown = recs
    if bucket_filter == "Eligible only":
        shown = [c for c in shown if c["recommendation"]["eligibility"] == "eligible"]
    elif bucket_filter != "All":
        shown = [c for c in shown if c["recommendation"]["bucket"] == bucket_filter.lower()]

    if search_text:
        needle = search_text.lower()
        shown = [c for c in shown if needle in (
            (c["program"].get("name", "") + " " + c["university"]["name"] + " " +
             c["program"].get("country", "") + " " + c["program"].get("field", "")).lower())]

    if sort_by == "Match score":
        shown = sorted(shown, key=lambda c: -c["recommendation"]["score"])
    elif sort_by == "Tuition (low to high)":
        shown = sorted(shown, key=lambda c: c["program"].get("annual_tuition") or 10**9)
    else:
        shown = sorted(shown, key=lambda c: c["program"].get("application_deadline") or "9999")

    st.markdown(f'<div class="sp-h2">{len(shown)} programmes</div>', unsafe_allow_html=True)

    try:
        saved_ids = {item["program"]["id"] for item in api.saved()["items"]}
    except ApiError:
        saved_ids = set()

    for card in shown:
        rec = card["recommendation"]
        program = card["program"]
        university = card["university"]
        program_id = program["id"]
        is_saved = program_id in saved_ids

        with st.expander(f"{program['name']} — {university['name']} · "
                         f"{rec['score']:.1f} · {rec['bucket'].title()}"):
            st.markdown(ui.program_card_html(program, rec, is_saved), unsafe_allow_html=True)

            # actions
            a1, a2, a3, a4, a5 = st.columns(5)
            with a1:
                if is_saved:
                    if st.button("Remove from saved", key=f"unsave_{program_id}", use_container_width=True):
                        try:
                            api.unsave(program_id)
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)
                else:
                    if st.button("Save to my universities", key=f"save_{program_id}",
                                 type="primary", use_container_width=True):
                        try:
                            api.save(program_id, rec.get("id"))
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)
            with a2:
                if st.button("Create application plan", key=f"plan_{program_id}", use_container_width=True):
                    try:
                        app_row = api.create_application(program_id)
                        api.generate_plan(app_row["id"])
                        st.session_state["active_application"] = app_row["id"]
                        st.query_params["page"] = "planner"
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)
            with a3:
                if st.button("Compare", key=f"cmp_{program_id}", use_container_width=True):
                    selected = set(st.session_state.get("compare_ids", []))
                    selected.add(program_id)
                    st.session_state["compare_ids"] = list(selected)[:3]
                    st.query_params["page"] = "compare"
                    st.rerun()
            with a4:
                if st.button("Exclude", key=f"excl_{program_id}", use_container_width=True):
                    try:
                        api.exclude(program_id, "Not interested")
                        st.rerun()
                    except ApiError as exc:
                        st.error(exc.message)
            with a5:
                if program.get("official_program_url"):
                    st.link_button("Official page ↗", program["official_program_url"], use_container_width=True)

            # details tabs
            t1, t2, t3, t4 = st.tabs(["Why recommended", "Eligibility checks", "Score breakdown", "Scholarships & sources"])
            with t1:
                for reason in rec.get("reasons") or []:
                    st.markdown(f"- {reason}")
                if rec.get("missing_info"):
                    st.markdown(
                        '<div class="sp-card sp-card-tight" style="margin-top:.6rem;border-left:3px solid #b7791f">'
                        '<b style="font-size:.84rem">Needs confirmation</b>'
                        f'<div style="font-size:.82rem;color:#475569;margin-top:.25rem">'
                        f'{ui.esc(", ".join(rec["missing_info"]))}</div></div>',
                        unsafe_allow_html=True,
                    )
                if rec.get("explanation_source") == "llm":
                    st.caption("Wording refined by the LLM from the deterministic facts above.")
            with t2:
                st.markdown(ui.checks_html(rec.get("checks") or []), unsafe_allow_html=True)
            with t3:
                st.markdown(ui.score_breakdown_html(rec.get("score_breakdown") or {}), unsafe_allow_html=True)
            with t4:
                scholarships = card.get("scholarships") or []
                if scholarships:
                    rows = []
                    for s in scholarships:
                        match = next((m for m in (rec.get("scholarship_matches") or [])
                                      if m.get("name") == s.get("name")), None)
                        covered = match and match.get("eligible_by_profile")
                        rows.append(
                            '<div class="sp-row"><div class="grow">'
                            f'<div style="font-weight:620">{ui.esc(s.get("name"))}</div>'
                            f'<div class="sp-muted">{ui.esc(s.get("coverage", "").replace("_", " "))}'
                            + (f' · {ui.money(s.get("amount_per_year"), s.get("currency") or "EUR")}'
                               if s.get("amount_per_year") else "")
                            + (f' · deadline {ui.esc(s.get("deadline"))}' if s.get("deadline") else "")
                            + "</div></div>"
                            + (ui.pill("Likely eligible", "green") if covered
                               else ui.pill("Check criteria", "amber"))
                            + "</div>"
                        )
                    ui.card("".join(rows))
                else:
                    st.caption("No scholarships published for this programme in the catalog.")

                sources = []
                if program.get("official_program_url"):
                    sources.append(("Programme page", program["official_program_url"]))
                if program.get("official_requirements_url") and \
                        program["official_requirements_url"] != program.get("official_program_url"):
                    sources.append(("Admission requirements", program["official_requirements_url"]))
                if sources:
                    st.markdown('<div class="sp-stat-label" style="margin-top:.8rem">Official sources</div>',
                                unsafe_allow_html=True)
                    for label, url in sources:
                        st.markdown(f"- [{label}]({url})")
                    st.caption(f"Data last verified: {program.get('last_verified') or 'unknown'}"
                               + (f" · {program.get('verification_note')}" if program.get("verification_note") else ""))
