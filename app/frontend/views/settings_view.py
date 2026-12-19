"""Settings — account details, system status and catalog provenance."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui


def render(api: Api) -> None:
    ui.page_header("Settings", "Account details, system status and data provenance.", "Account")

    user = st.session_state.get("user") or {}
    c1, c2 = st.columns(2, gap="large")

    with c1:
        st.markdown('<div class="sp-h2">Account</div>', unsafe_allow_html=True)
        ui.card(
            f'<div class="sp-row"><div class="grow">Name</div><b>{ui.esc(user.get("full_name"))}</b></div>'
            f'<div class="sp-row"><div class="grow">Email</div><b>{ui.esc(user.get("email"))}</b></div>'
            f'<div class="sp-row"><div class="grow">Role</div><b>{ui.esc(user.get("role"))}</b></div>',
            tight=True,
        )
        st.caption("Profile editing lives under My Profile. Rerunning a search never deletes your "
                   "saved programmes, documents or application progress.")

        st.markdown('<div class="sp-h2">Data & privacy</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="sp-card sp-card-tight" style="font-size:.84rem;color:#475569;line-height:1.6">'
            'Your profile, documents and application progress are stored in the StudyPath database '
            'and are associated only with your account. Uploaded files are kept on the server '
            'filesystem under your user id.'
            '<br><br><b>Important:</b> the programme catalog shipped with this project is a '
            '<i>prototype sample dataset</i> compiled for an academic demonstration. Always confirm '
            'fees, deadlines and requirements on the official programme page before applying.'
            '</div>', unsafe_allow_html=True,
        )

    with c2:
        st.markdown('<div class="sp-h2">System status</div>', unsafe_allow_html=True)
        try:
            health = api.health()
            catalog = health.get("catalog", {})
            llm_info = health.get("llm", {})
            mcp = health.get("mcp", {})
            ui.card(
                f'<div class="sp-row"><div class="grow">API status</div>'
                f'{ui.pill("online", "green")}</div>'
                f'<div class="sp-row"><div class="grow">Catalog programmes</div>'
                f'<b>{catalog.get("programs")}</b></div>'
                f'<div class="sp-row"><div class="grow">Universities</div>'
                f'<b>{catalog.get("universities")}</b></div>'
                f'<div class="sp-row"><div class="grow">Countries</div>'
                f'<b>{catalog.get("countries")}</b></div>'
                f'<div class="sp-row"><div class="grow">Data last verified</div>'
                f'<b>{ui.esc(catalog.get("last_verified") or "—")}</b></div>'
                f'<div class="sp-row"><div class="grow">MCP transport</div>'
                f'{ui.pill(mcp.get("transport", "inprocess"), "brand")}</div>'
                f'<div class="sp-row"><div class="grow">LLM explanations</div>'
                f'{ui.pill("enabled" if llm_info.get("enabled") else "template fallback", "green" if llm_info.get("enabled") else "grey")}</div>',
                tight=True,
            )
            if not llm_info.get("enabled"):
                st.caption("No LLM API key is configured, so recommendation explanations are "
                           "generated from deterministic templates. The pipeline is fully functional "
                           "without it.")
        except ApiError as exc:
            st.error(exc.message)
