"""Compare up to three programmes side by side using real retrieved data."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def _value(program: dict, detail: dict, recommendation: dict | None, key: str) -> str:
    if key == "tuition":
        return ui.money(program.get("annual_tuition"), program.get("currency") or "EUR")
    if key == "total":
        if recommendation and recommendation.get("estimated_annual_cost"):
            return ui.money(recommendation["estimated_annual_cost"],
                            recommendation.get("cost_currency") or "EUR") + " (est.)"
        return "—"
    if key == "cgpa":
        reqs = [r for r in detail.get("requirements", []) if r["kind"] == "min_cgpa"]
        if not reqs:
            return "Not published"
        return reqs[0].get("value") or str(reqs[0].get("numeric_value") or "Not published")
    if key == "ielts":
        reqs = [r for r in detail.get("requirements", []) if r["kind"] in ("ielts", "toefl")]
        if not reqs:
            return "Not published"
        return ", ".join(f"{r['kind'].upper()} {r.get('numeric_value') or r.get('value')}" for r in reqs)
    if key == "deadline":
        return program.get("application_deadline") or "Not published"
    if key == "intakes":
        return ", ".join(program.get("intakes") or []) or "Not published"
    if key == "scholarship":
        sch = detail.get("scholarships") or []
        return f"{len(sch)} listed" if sch else "None listed"
    if key == "eligibility":
        return recommendation.get("eligibility", "—") if recommendation else "—"
    if key == "score":
        return f'{recommendation["score"]:.1f} / 100' if recommendation else "—"
    if key == "verified":
        return program.get("last_verified") or "unknown"
    return "—"


LABELS = {
    "tuition": "Annual tuition",
    "total": "Estimated total / year",
    "cgpa": "CGPA requirement",
    "ielts": "English requirement",
    "deadline": "Application deadline",
    "intakes": "Intakes",
    "scholarship": "Scholarships",
    "eligibility": "Your eligibility",
    "score": "Match score",
    "verified": "Data last verified",
}


def render(api: Api) -> None:
    ui.page_header("Compare programmes",
                   "A side-by-side view of tuition, requirements, deadlines and funding. Missing "
                   "values say “Not published” — nothing is invented.",
                   "Decision support")

    try:
        saved = api.saved()["items"]
        recommendations = (st.session_state.get("last_search") or {})
        rec_by_program = {
            c["program"]["id"]: c["recommendation"]
            for c in (recommendations.get("recommendations") or [])
        }
    except ApiError as exc:
        st.error(exc.message)
        return

    if not saved:
        ui.empty_state("Nothing to compare yet",
                       "Save at least two programmes, then return here.", "⇄")
        if st.button("View recommendations", type="primary"):
            st.query_params["page"] = "recommendations"
            st.rerun()
        return

    options = {f'{i["program"]["name"]} — {i["program"]["university_name"]}': i["program"]["id"]
               for i in saved}
    labels = list(options.keys())

    default_ids = st.session_state.get("compare_ids") or []
    default_labels = [label for label, pid in options.items() if pid in default_ids][:3] or labels[:min(3, len(labels))]

    chosen = st.multiselect("Select two or three programmes", labels, default=default_labels,
                            max_selections=3)
    if len(chosen) < 2:
        st.info("Select at least two programmes to compare.")
        return

    program_ids = [options[label] for label in chosen]
    details = []
    for pid in program_ids:
        try:
            details.append(api.program_detail(pid))
        except ApiError as exc:
            st.error(exc.message)
            return

    st.write("")
    header = "".join(
        f'<th style="text-align:left;padding:.6rem .8rem;font-size:.8rem;color:#475569;font-weight:700;'
        f'border-bottom:2px solid #e6e8f0">{ui.esc(labels[i])}</th>'
        for i in range(len(program_ids))
    )
    rows: list[str] = []
    for key, label in LABELS.items():
        cells = "".join(
            f'<td style="padding:.6rem .8rem;font-size:.84rem;color:#0f172a;border-bottom:1px solid #eef0f6">'
            f'{ui.esc(_value(d["program"], d, rec_by_program.get(d["program"]["id"]), key))}</td>'
            for d in details
        )
        rows.append(
            f'<tr><td style="padding:.6rem .8rem;font-size:.78rem;color:#64748b;font-weight:650;'
            f'border-bottom:1px solid #eef0f6;white-space:nowrap">{ui.esc(label)}</td>{cells}</tr>'
        )

    st.markdown(
        '<div class="sp-card" style="overflow-x:auto;padding:0">'
        f'<table style="width:100%;border-collapse:collapse"><thead><tr>'
        f'<th style="text-align:left;padding:.6rem .8rem;font-size:.78rem;color:#94a3b8;font-weight:700;'
        f'border-bottom:2px solid #e6e8f0">Criteria</th>{header}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table></div>',
        unsafe_allow_html=True,
    )

    # per-programme verdicts
    st.markdown('<div class="sp-h2">Eligibility for your profile</div>', unsafe_allow_html=True)
    cols = st.columns(len(program_ids))
    for col, detail in zip(cols, details):
        program = detail["program"]
        with col:
            try:
                verdict = api.eligibility(program["id"])
            except ApiError as exc:
                st.error(exc.message)
                continue
            st.markdown(ui.program_card_html(program), unsafe_allow_html=True)
            st.markdown(
                f'<div style="margin:-.4rem 0 .7rem">{ui.eligibility_pill(verdict["eligibility"])}</div>'
                f'<p style="font-size:.83rem;color:#475569">{ui.esc(verdict.get("summary", ""))}</p>',
                unsafe_allow_html=True,
            )
            st.markdown(ui.checks_html(verdict.get("checks") or []), unsafe_allow_html=True)
