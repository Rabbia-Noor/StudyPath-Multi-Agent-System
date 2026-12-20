"""Hand-drawn SVG/CSS charts for the dashboard.

Everything here returns an HTML string for `st.markdown(..., unsafe_allow_html=True)`.
No plotting library, no CDN, no JavaScript: the charts are inline SVG plus a
couple of CSS keyframe animations defined in `theme.py` (`.sp-chart` block), so
they render identically offline and inside sandboxed previews.

Colours come from the five-colour palette only; every string is escaped.
"""
from __future__ import annotations

import html
import math
from typing import Any, Iterable

#: the only colours used in charts
TONE = {
    "ink": "#041420",
    "deep": "#11505a",
    "brand": "#4b7273",
    "sage": "#86b9b1",
    "pale": "#cfd6d6",
    "green": "#2f7d63",
    "amber": "#b07d2b",
    "red": "#a23b32",
    "slate": "#5f7b79",
    "white": "#ffffff",
}

_RING_R = 52.0           # radius used inside a 140 x 140 viewBox
_RING_C = 2 * math.pi * _RING_R


def _e(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


# --------------------------------------------------------------------------- donut
def donut(
    segments: Iterable[tuple[str, float, str]],
    center_value: str = "",
    center_label: str = "",
    size: int = 176,
    thickness: float = 15.0,
) -> str:
    """Ring chart.

    `segments` is a list of `(label, value, colour)`. Zero-total renders a full
    pale ring so the card never looks broken.
    """
    items = [(label, max(0.0, float(value)), color) for label, value, color in segments]
    total = sum(v for _, v, _ in items)

    if total <= 0:
        arc = (
            f'<circle cx="70" cy="70" r="{_RING_R}" fill="none" stroke="{TONE["pale"]}" '
            f'stroke-width="{thickness}" stroke-linecap="round"/>'
        )
        legend = ""
    else:
        parts: list[str] = []
        offset = 0.0
        for label, value, color in items:
            if value <= 0:
                continue
            length = _RING_C * (value / total)
            # leave a small gap between adjacent arcs so they read as separate
            gap = min(4.0, length * 0.18)
            parts.append(
                f'<circle cx="70" cy="70" r="{_RING_R}" fill="none" stroke="{color}" '
                f'stroke-width="{thickness}" stroke-linecap="butt" '
                f'stroke-dasharray="{max(length - gap, 0.5):.2f} {_RING_C:.2f}" '
                f'stroke-dashoffset="{-offset:.2f}" class="sp-arc"/>'
            )
            offset += length
        arc = "".join(parts)
        legend = "".join(
            f'<div class="sp-ch-legend-item">'
            f'<span class="sp-ch-dot" style="background:{color}"></span>'
            f'<span class="sp-ch-legend-label">{_e(label)}</span>'
            f'<b class="sp-ch-legend-value">{v:,.0f}</b></div>'
            for label, v, color in items
        )

    center = (
        '<div class="sp-ch-center">'
        + (f'<div class="sp-ch-center-value">{_e(center_value)}</div>' if center_value else "")
        + (f'<div class="sp-ch-center-label">{_e(center_label)}</div>' if center_label else "")
        + "</div>"
    )

    return (
        f'<div class="sp-ch-donut" style="--sp-ch-size:{size}px">'
        f'<div class="sp-ch-donut-wrap" style="width:{size}px;height:{size}px">'
        '<svg viewBox="0 0 140 140" width="100%" height="100%" role="img" '
        'aria-hidden="true" style="transform:rotate(-90deg)">'
        f"{arc}</svg>{center}</div>"
        + (f'<div class="sp-ch-legend">{legend}</div>' if legend else "")
        + "</div>"
    )


# --------------------------------------------------------------------------- ring
def ring(percent: float, value_text: str | None = None, label: str = "",
         size: int = 84, thickness: float = 9.0) -> str:
    """Small progress ring — used per application as a readiness gauge."""
    pct = max(0.0, min(100.0, float(percent or 0)))
    filled = _RING_C * (pct / 100.0)
    color = TONE["green"] if pct >= 75 else TONE["brand"] if pct >= 40 else TONE["amber"]
    text = value_text if value_text is not None else f"{pct:.0f}%"
    return (
        f'<div class="sp-ch-ring" style="width:{size}px;height:{size}px;flex:none">'
        '<svg viewBox="0 0 140 140" width="100%" height="100%" aria-hidden="true" '
        'style="transform:rotate(-90deg)">'
        f'<circle cx="70" cy="70" r="{_RING_R}" fill="none" stroke="#e3eae9" stroke-width="{thickness}"/>'
        f'<circle cx="70" cy="70" r="{_RING_R}" fill="none" stroke="{color}" '
        f'stroke-width="{thickness}" stroke-linecap="round" class="sp-arc" '
        f'stroke-dasharray="{filled:.2f} {_RING_C:.2f}"/>'
        "</svg>"
        f'<div class="sp-ch-center"><div class="sp-ch-center-value sp-ch-center-value-sm">'
        f"{_e(text)}</div>{f'<div class=sp-ch-center-label>{_e(label)}</div>' if label else ''}</div>"
        "</div>"
    )


# --------------------------------------------------------------------------- bars
def hbars(rows: list[dict[str, Any]], max_value: float | None = None, show_pct: bool = True) -> str:
    """Horizontal bar list.

    Each row: `{"label", "value", "display"?, "sub"?, "tone"?, "pct"?}`.
    `pct` (0-100) overrides the width when the value is not the scale.
    """
    if not rows:
        return '<p class="sp-muted">Nothing to show yet.</p>'
    scale = max_value if max_value is not None else max((float(r.get("value") or 0) for r in rows), default=1.0)
    scale = scale or 1.0

    out: list[str] = []
    for i, row in enumerate(rows):
        value = float(row.get("value") or 0)
        pct = float(row["pct"]) if row.get("pct") is not None else 100.0 * value / scale
        pct = max(0.0, min(100.0, pct))
        color = TONE.get(row.get("tone") or "brand", TONE["brand"])
        display = row.get("display")
        if display is None:
            display = f"{value:,.0f}" + ("%" if show_pct and max_value is None else "")
        sub = row.get("sub")
        out.append(
            f'<div class="sp-ch-bar" style="animation-delay:{0.05 * i:.2f}s">'
            '<div class="sp-ch-bar-head">'
            f'<span class="sp-ch-bar-label">{_e(row.get("label"))}</span>'
            f'<span class="sp-ch-bar-value">{_e(display)}</span></div>'
            f'<div class="sp-ch-bar-track"><span class="sp-ch-bar-fill" '
            f'style="width:{pct:.1f}%;background:{color}"></span></div>'
            + (f'<div class="sp-ch-bar-sub">{_e(sub)}</div>' if sub else "")
            + "</div>"
        )
    return f'<div class="sp-ch-bars">{"".join(out)}</div>'


# --------------------------------------------------------------------------- stat tile
def tile(label: str, value: str, hint: str = "", icon: str = "◆",
         accent: str = "brand", pct: float | None = None) -> str:
    """A KPI tile with an accent bar and an optional mini progress track."""
    color = TONE.get(accent, TONE["brand"])
    bar = ""
    if pct is not None:
        clamped = max(0.0, min(100.0, float(pct)))
        bar = (
            '<div class="sp-ch-tile-track">'
            f'<span style="width:{clamped:.1f}%;background:{color}"></span></div>'
        )
    return (
        f'<div class="sp-ch-tile" style="--sp-accent:{color}">'
        f'<div class="sp-ch-tile-top">'
        f'<span class="sp-ch-tile-label">{_e(label)}</span>'
        f'<span class="sp-ch-tile-icon" style="color:{color}">{icon}</span></div>'
        f'<div class="sp-ch-tile-value">{_e(value)}</div>'
        + (f'<div class="sp-ch-tile-hint">{_e(hint)}</div>' if hint else "")
        + bar
        + "</div>"
    )


# --------------------------------------------------------------------------- sparkline
def spark(values: list[float], width: int = 132, height: int = 34,
          color: str | None = None) -> str:
    """Tiny trend line with a soft area fill."""
    stroke = color or TONE["sage"]
    vals = [float(v) for v in values if v is not None]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = width / (len(vals) - 1)
    pts = [(i * step, height - 3 - (v - lo) / span * (height - 8)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"0,{height} " + line + f" {width},{height}"
    return (
        f'<svg class="sp-ch-spark" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        'preserveAspectRatio="none" aria-hidden="true">'
        f'<polygon points="{area}" fill="{stroke}" opacity=".16"/>'
        f'<polyline points="{line}" fill="none" stroke="{stroke}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )
