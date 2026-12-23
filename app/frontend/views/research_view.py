"""Member 2: University research — browse catalog and verify programmes."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui
from app.frontend.views.profile_view import COUNTRIES

BADGES = {
    "verified": "✅ Verified",
    "needs_verification": "🟡 Needs verification",
}


def _badge(quality: str | None) -> str:
    return BADGES.get(quality or "", quality or "Unknown")


def _browse(api: Api) -> None:
    try:
        meta = api.catalog_meta()
    except ApiError as exc:
        st.error(exc.message)
        return

    c1, c2, c3 = st.columns(3)
    with c1:
        q = st.text_input("Search", placeholder="university, programme or field")
    with c2:
        country = st.selectbox("Country", ["(all)"] + COUNTRIES)
    with c3:
        level = st.selectbox("Degree level", ["(all)"] + (meta.get("degree_levels") or []))

    try:
        data = api.catalog_programs(
            q=q, country=None if country == "(all)" else country,
            degree_level=None if level == "(all)" else level, limit=200)
    except ApiError as exc:
        st.error(exc.message)
        return

    programs = data.get("programs") or []
    if country != "(all)":
        programs = [p for p in programs if p.get("country") == country]
    if not programs:
        st.info("No programmes match these filters.")
        return

    st.caption(f"{len(programs)} programmes")
    st.dataframe(
        [{
            "Programme": p["name"], "University": p["university_name"], "Country": p["country"],
            "Level": p["degree_level"], "Field": p["field"],
            "Tuition / year": f'{p["annual_tuition"]:,.0f} {p["currency"]}' if p.get("annual_tuition") is not None else "Not published",
            "Deadline": p.get("application_deadline") or "Not published",
            "Status": _badge(p.get("data_quality")),
            "Last verified": p.get("last_verified") or "-",
        } for p in programs],
        use_container_width=True, hide_index=True,
    )

    labels = {f'{p["name"]} · {p["university_name"]} ({p["id"]})': p["id"] for p in programs}
    choice = st.selectbox("Open programme details", ["(select)"] + list(labels))
    if choice != "(select)":
        _detail(api, labels[choice])


def _detail(api: Api, program_id: str) -> None:
    try:
        d = api.program_detail(program_id)
    except ApiError as exc:
        st.error(exc.message)
        return

    p = d.get("program") or {}
    u = d.get("university") or {}
    st.markdown(f"### {p.get('name')}")
    st.write(f"**{u.get('name')}** · {u.get('city') or ''} {u.get('country') or ''}")
    st.write(f"**Status:** {_badge(p.get('data_quality'))} · **Last verified:** {p.get('last_verified') or '-'}")
    if p.get("verification_note"):
        st.caption(p["verification_note"])

    a, b, c = st.columns(3)
    a.metric("Tuition / year", f'{p["annual_tuition"]:,.0f} {p.get("currency", "")}'
             if p.get("annual_tuition") is not None else "Not published")
    b.metric("Deadline", p.get("application_deadline") or "Not published")
    c.metric("Duration", f'{p["duration_years"]} yrs' if p.get("duration_years") else "Not published")
    st.write("**Intakes:** " + (", ".join(p.get("intakes") or []) or "Not published"))

    st.markdown("**Admission requirements**")
    reqs = d.get("requirements") or []
    if reqs:
        st.dataframe([{"Type": r["kind"], "Requirement": r["label"], "Value": r.get("value") or "-",
                       "Priority": r["priority"], "Verified": "yes" if r.get("verified") else "no"}
                      for r in reqs], use_container_width=True, hide_index=True)
    else:
        st.caption("No requirements recorded.")

    st.markdown("**Scholarships**")
    schol = d.get("scholarships") or []
    if schol:
        st.dataframe([{"Name": s["name"], "Coverage": s["coverage"],
                       "Amount / year": s.get("amount_per_year") or "-",
                       "Deadline": s.get("deadline") or "-", "Link": s.get("url") or "-"}
                      for s in schol], use_container_width=True, hide_index=True)
    else:
        st.caption("No scholarships recorded.")

    st.markdown("**Official sources**")
    for s in d.get("sources") or []:
        st.markdown(f"- [{s.get('title') or s['url']}]({s['url']}) · verified {s.get('last_verified') or '-'}")
    if not d.get("sources") and p.get("official_program_url"):
        st.markdown(f"- [{p['official_program_url']}]({p['official_program_url']})")

    if p.get("data_quality") == "needs_verification":
        st.warning("Auto-extracted data. Compare it with the official page, then mark it verified.")
        note = st.text_input("Verification note (optional)", key=f"vnote_{program_id}")
        if st.button("Mark as verified", type="primary", key=f"verify_{program_id}"):
            try:
                api.verify_program(program_id, note or None)
                st.success("Marked as verified.")
                st.rerun()
            except ApiError as exc:
                st.error(exc.message)


def render(api: Api) -> None:
    ui.page_header("University research",
                   "Browse the catalog and verify auto-discovered programmes.",
                   "Research & discovery")
    _browse(api)