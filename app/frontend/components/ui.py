"""Reusable HTML components for the StudyPath Streamlit UI."""
from __future__ import annotations

import html
from typing import Any

import streamlit as st

ELIGIBILITY_META = {
    "eligible": ("green", "✓ Eligible"),
    "potentially_eligible": ("amber", "◐ Needs confirmation"),
    "not_eligible": ("red", "✕ Not eligible"),
}
BUCKET_META = {
    "ambitious": ("purple", "Ambitious"),
    "target": ("brand", "Target"),
    "safer": ("green", "Safer"),
    "excluded": ("grey", "Excluded"),
}
STATUS_META = {
    "shortlisted": ("grey", "Shortlisted"),
    "preparing_documents": ("brand", "Preparing documents"),
    "ready_to_apply": ("amber", "Ready to apply"),
    "submitted": ("brand", "Submitted"),
    "under_review": ("amber", "Under review"),
    "interview": ("amber", "Interview"),
    "accepted": ("green", "Accepted"),
    "rejected": ("red", "Rejected"),
    "withdrawn": ("grey", "Withdrawn"),
}
CHECK_META = {
    "pass": ("green", "✓"),
    "fail": ("red", "✕"),
    "unknown": ("amber", "?"),
    "not_required": ("grey", "–"),
}


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""))


def pill(text: str, tone: str = "grey") -> str:
    return f'<span class="sp-pill {tone}">{esc(text)}</span>'


def eligibility_pill(value: str) -> str:
    tone, label = ELIGIBILITY_META.get(value, ("grey", value))
    return pill(label, tone)


def bucket_pill(value: str) -> str:
    tone, label = BUCKET_META.get(value, ("grey", value))
    return pill(label, tone)


def status_pill(value: str) -> str:
    tone, label = STATUS_META.get(value, ("grey", value))
    return pill(label, tone)


def progress_bar(percent: int, tone: str = "") -> str:
    pct = max(0, min(100, int(percent)))
    cls = "sp-bar green" if tone == "green" else "sp-bar"
    return f'<div class="{cls}"><span style="width:{pct}%"></span></div>'


def stat(label: str, value: str, hint: str = "", compact: bool = False) -> str:
    """A KPI tile. `compact` shrinks the value so long phrases still fit one line."""
    cls = "sp-stat-value sp-stat-value-sm" if compact else "sp-stat-value"
    return (
        f'<div class="sp-stat"><div class="sp-stat-label">{esc(label)}</div>'
        f'<div class="{cls}">{esc(value)}</div>'
        + (f'<div class="sp-stat-hint">{esc(hint)}</div>' if hint else "")
        + "</div>"
    )


def form_head(title: str, subtitle: str = "") -> None:
    """Heading + one-line explanation rendered *inside* a Streamlit form.

    A form is the visual unit on the profile page, so its title belongs in the
    card rather than floating above it. Accepts already-safe strings (titles are
    ours); `subtitle` is escaped.
    """
    st.markdown(
        '<div class="sp-form-head">'
        f'<div class="sp-form-title">{title}</div>'
        + (f'<p class="sp-form-sub">{esc(subtitle)}</p>' if subtitle else "")
        + "</div>",
        unsafe_allow_html=True,
    )


def section(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    st.markdown(
        (f'<p class="sp-eyebrow">{esc(eyebrow)}</p>' if eyebrow else "")
        + f'<div class="sp-h2">{esc(title)}</div>'
        + (f'<p class="sp-sub">{esc(subtitle)}</p>' if subtitle else ""),
        unsafe_allow_html=True,
    )


def page_header(title: str, subtitle: str = "", eyebrow: str = "") -> None:
    st.markdown(
        (f'<p class="sp-eyebrow">{esc(eyebrow)}</p>' if eyebrow else "")
        + f'<div class="sp-h1">{esc(title)}</div>'
        + (f'<p class="sp-sub">{esc(subtitle)}</p>' if subtitle else ""),
        unsafe_allow_html=True,
    )


def money(amount: float | None, currency: str = "EUR") -> str:
    if amount is None:
        return "Not published"
    return f"{currency} {amount:,.0f}"


def card(body_html: str, tight: bool = False) -> None:
    cls = "sp-card sp-card-tight" if tight else "sp-card"
    st.markdown(f'<div class="{cls}">{body_html}</div>', unsafe_allow_html=True)


# --------------------------------------------------------------------------- program card
def program_card_html(program: dict[str, Any], recommendation: dict[str, Any] | None = None,
                      saved: bool = False) -> str:
    """Programme card: title, key facts and (optionally) match details.

    Returns a complete `.sp-card` block — callers render it with
    `st.markdown(..., unsafe_allow_html=True)`.
    """
    rec = recommendation or {}
    bits: list[str] = []

    meta_row = [
        pill(program.get("country") or "—", "grey"),
        pill(program.get("degree_level") or "—", "grey"),
        pill(f"{program.get('field') or '—'}", "grey"),
    ]
    if program.get("is_public"):
        meta_row.append(pill("Public university", "brand"))
    if program.get("data_quality") == "needs_verification":
        meta_row.append(pill("Needs verification", "amber"))
    bits.append(
        '<div class="sp-card-head"><div>'
        f'<div class="sp-card-title">{esc(program.get("name"))}</div>'
        f'<div class="sp-card-uni">{esc(program.get("university_name"))}'
        + (f' · {esc(program.get("city"))}' if program.get("city") else "")
        + "</div></div>"
        + (f'<div>{bucket_pill(rec.get("bucket", ""))}</div>' if rec.get("bucket") else "")
        + "</div>"
    )
    bits.append(f'<div style="margin:.65rem 0 .5rem;display:flex;gap:.35rem;flex-wrap:wrap">{"".join(meta_row)}</div>')

    fact_row = []
    fact_row.append(("Tuition / year", money(program.get("annual_tuition"), program.get("currency") or "EUR")))
    fact_row.append(("Deadline", program.get("application_deadline") or "Not published"))
    # Only show match facts that actually exist. A saved programme has a bucket
    # but no score snapshot, and printing "0.0 / 100" for it would be a lie.
    if rec.get("score") is not None:
        fact_row.append(("Match score", f'{rec["score"]:.1f} / 100'))
    if rec.get("estimated_annual_cost") is not None:
        fact_row.append(("Est. total / year",
                         money(rec["estimated_annual_cost"], rec.get("cost_currency") or "EUR")))
    bits.append('<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:.55rem;margin-top:.4rem">')
    for label, value in fact_row:
        bits.append(
            '<div style="background:#fafbfe;border:1px solid #eef0f6;border-radius:9px;padding:.5rem .6rem">'
            f'<div style="font-size:.63rem;letter-spacing:.08em;text-transform:uppercase;color:#94a3b8;font-weight:700">{esc(label)}</div>'
            f'<div style="font-size:.84rem;font-weight:650;color:#0f172a;margin-top:.15rem">{esc(value)}</div></div>'
        )
    bits.append("</div>")

    status_bits = []
    if rec.get("eligibility"):
        status_bits.append(eligibility_pill(rec["eligibility"]))
    if saved:
        status_bits.append(pill("Saved", "green"))
    if status_bits:
        bits.append(
            '<div style="margin-top:.65rem;display:flex;gap:.35rem;flex-wrap:wrap">'
            + " ".join(status_bits) + "</div>"
        )
    return f'<div class="sp-card">{"".join(bits)}</div>'


# --------------------------------------------------------------------------- checks table
def checks_html(checks: list[dict[str, Any]]) -> str:
    if not checks:
        return '<p class="sp-muted">No published requirements available for this programme.</p>'
    rows: list[str] = []
    for c in checks:
        tone, mark = CHECK_META.get(c.get("status", "unknown"), ("grey", "?"))
        process = c.get("process")
        label = c.get("label") or c.get("kind")
        req_value = c.get("required_value")
        student = c.get("student_value")
        detail = c.get("detail") or ""
        tag = pill("Process step", "grey") if process else (
            pill("Mandatory", "red") if c.get("required") else pill("Optional", "grey"))
        rows.append(
            '<div style="display:flex;gap:.7rem;padding:.55rem 0;border-bottom:1px solid #eef0f6;align-items:flex-start">'
            f'<div style="width:22px;height:22px;border-radius:50%;display:grid;place-items:center;'
            f'font-size:.72rem;font-weight:800;flex:none;margin-top:.1rem;'
            f'background:{"#e6f7f1" if tone == "green" else "#fef4e2" if tone == "amber" else "#fdecea" if tone == "red" else "#eef1f6"};'
            f'color:{"#0f9d6e" if tone == "green" else "#b7791f" if tone == "amber" else "#c0392b" if tone == "red" else "#64748b"}'
            f'">{mark}</div>'
            '<div style="flex:1;min-width:0">'
            f'<div style="font-size:.85rem;font-weight:620;color:#0f172a">{esc(label)} {tag}</div>'
            + (f'<div style="font-size:.78rem;color:#475569;margin-top:.15rem">'
               f'You: <b>{esc(student or "—")}</b> · Required: <b>{esc(req_value or "not published")}</b></div>'
               if (student or req_value) else "")
            + (f'<div style="font-size:.76rem;color:#94a3b8;margin-top:.15rem">{esc(detail)}</div>' if detail else "")
            + "</div></div>"
        )
    return "".join(rows)


def score_breakdown_html(breakdown: dict[str, Any]) -> str:
    if not breakdown:
        return ""
    labels = {
        "academic": "Academic compatibility",
        "budget": "Budget compatibility",
        "preference": "Country / programme fit",
        "scholarship": "Scholarship compatibility",
        "language": "Language compatibility",
    }
    rows: list[str] = []
    for key, data in breakdown.items():
        pct = int(round(100 * data.get("raw", 0)))
        rows.append(
            '<div style="margin-bottom:.6rem">'
            '<div style="display:flex;justify-content:space-between;font-size:.79rem;margin-bottom:.22rem">'
            f'<span style="font-weight:650;color:#0f172a">{esc(labels.get(key, key))}</span>'
            f'<span style="color:#475569">{data.get("points", 0):.0f} / {data.get("max_points", 0):.0f} pts '
            f'({int(data.get("weight", 0) * 100)}%)</span></div>'
            + progress_bar(pct)
            + (f'<div style="font-size:.74rem;color:#94a3b8;margin-top:.22rem">{esc(data.get("note", ""))}</div>')
            + "</div>"
        )
    return "".join(rows)


def empty_state(title: str, body: str, icon: str = "◆") -> None:
    st.markdown(
        '<div class="sp-card" style="text-align:center;padding:2.4rem 1.5rem">'
        f'<div style="font-size:1.6rem;color:#c7cbf5;margin-bottom:.5rem">{icon}</div>'
        f'<div style="font-size:1rem;font-weight:700;color:#0f172a">{esc(title)}</div>'
        f'<div style="font-size:.86rem;color:#475569;margin-top:.35rem;max-width:460px;margin-inline:auto">{esc(body)}</div>'
        "</div>",
        unsafe_allow_html=True,
    )
