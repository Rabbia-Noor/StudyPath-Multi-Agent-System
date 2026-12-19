"""Documents — upload, extraction, gap analysis and CV review."""
from __future__ import annotations

import streamlit as st

from app.frontend.api_client import Api, ApiError
from app.frontend.components import ui

READABILITY_META = {
    "ok": ("green", "Readable"),
    "low": ("amber", "Low text"),
    "unreadable": ("red", "No text found"),
    "unknown": ("grey", "Not analysed"),
}


def render(api: Api) -> None:
    ui.page_header("Documents",
                   "Upload transcripts, certificates and test scores. StudyPath extracts readable "
                   "text and compares what you have against each programme's requirements.",
                   "Document readiness")

    try:
        docs = api.documents()
        types = api.document_types()["types"]
    except ApiError as exc:
        st.error(exc.message)
        return

    # ---- uploader
    st.markdown('<div class="sp-h2">Upload a document</div>', unsafe_allow_html=True)
    with st.form("upload_form"):
        c1, c2 = st.columns([2, 1])
        with c1:
            uploaded = st.file_uploader(
                "Choose a PDF, DOCX or text file",
                type=["pdf", "docx", "txt", "md", "png", "jpg", "jpeg"],
                label_visibility="collapsed",
            )
        with c2:
            declared = st.selectbox("Document type (optional hint)",
                                    ["(detect automatically)"] + [t["value"] for t in types],
                                    format_func=lambda v: "(detect automatically)" if v.startswith("(")
                                    else next(t["label"] for t in types if t["value"] == v))
        submitted = st.form_submit_button("Upload and analyse", type="primary")

    if submitted:
        if not uploaded:
            st.warning("Choose a file first.")
        else:
            with st.spinner("Extracting text and detecting the document type…"):
                try:
                    doc = api.upload_document(
                        uploaded.name, uploaded.getvalue(), uploaded.type,
                        None if declared.startswith("(") else declared,
                    )
                    st.success(f"Uploaded **{doc['filename']}** — detected as "
                               f"**{doc['detected_type']}** (confidence {doc['detection_confidence']}).")
                    st.rerun()
                except ApiError as exc:
                    st.error(exc.message)

    # ---- uploaded files
    st.markdown(f'<div class="sp-h2">Your documents ({len(docs)})</div>', unsafe_allow_html=True)
    if not docs:
        ui.empty_state("No documents yet",
                       "Upload your transcript and CV first — those are needed by every application.", "⎘")
    else:
        for doc in docs:
            tone, label = READABILITY_META.get(doc.get("readability", "unknown"), ("grey", "Unknown"))
            facts = doc.get("extracted_facts") or {}
            fact_bits = [f"{k}: {v}" for k, v in facts.items()
                         if k in ("ielts", "toefl", "gre", "cgpa", "words") and v]
            with st.expander(f"{doc['filename']} · {doc['detected_type']} · {label}"):
                st.markdown(
                    '<div style="display:flex;gap:.4rem;flex-wrap:wrap;margin-bottom:.5rem">'
                    + ui.pill(doc["detected_type"] or "other", "brand")
                    + ui.pill(label, tone)
                    + ui.pill(f'{doc.get("size_bytes", 0) / 1024:.0f} KB', "grey")
                    + ui.pill(f'{doc.get("extracted_chars", 0):,} chars', "grey")
                    + "</div>"
                    + "".join(f'<div class="sp-muted">Detected fact · {ui.esc(bit)}</div>' for bit in fact_bits),
                    unsafe_allow_html=True,
                )
                c1, c2 = st.columns([1, 1])
                with c1:
                    if doc["detected_type"] == "cv" and doc.get("text_extractable"):
                        if st.button("Review my CV", key=f"cv_{doc['id']}", use_container_width=True):
                            try:
                                review = api.cv_review(doc["id"])
                                st.session_state[f"cv_review_{doc['id']}"] = review
                            except ApiError as exc:
                                st.error(exc.message)
                with c2:
                    if st.button("Delete", key=f"del_{doc['id']}", use_container_width=True):
                        try:
                            api.delete_document(doc["id"])
                            st.rerun()
                        except ApiError as exc:
                            st.error(exc.message)

                review = st.session_state.get(f"cv_review_{doc['id']}")
                if review:
                    st.markdown(
                        f'<div class="sp-card sp-card-tight" style="margin-top:.6rem">'
                        f'<div style="display:flex;justify-content:space-between;align-items:center">'
                        f'<b style="font-size:.9rem">CV structure score</b>'
                        f'<span style="font-size:1.3rem;font-weight:760;color:#4f46e5">{review["score"]}/100</span></div>'
                        + ui.progress_bar(review["score"], "green" if review["score"] >= 75 else "")
                        + (f'<div style="margin-top:.6rem;font-size:.83rem"><b>Missing sections:</b> '
                           f'{ui.esc(", ".join(review["missing_sections"]))}</div>' if review["missing_sections"] else "")
                        + "".join(
                            f'<div style="margin-top:.5rem;font-size:.83rem">'
                            f'<span class="sp-pill {"red" if s["severity"] == "high" else "amber" if s["severity"] == "medium" else "grey"}" '
                            f'style="font-size:.62rem">{ui.esc(s["area"])}</span> '
                            f'{ui.esc(s["message"])}<div class="sp-muted">{ui.esc(s["why"])}</div></div>'
                            for s in review["suggestions"]
                        )
                        + "</div>", unsafe_allow_html=True,
                    )

    # ---- readiness across applications
    try:
        apps = api.applications()["items"]
    except ApiError:
        apps = []
    if apps:
        st.markdown('<div class="sp-h2">Document readiness per application</div>', unsafe_allow_html=True)
        for item in apps:
            app_id = item["application"]["id"]
            try:
                gaps = api._request("GET", f"/api/applications/{app_id}/gaps")
            except ApiError:
                continue
            ready = gaps.get("readiness_percent", 0)
            st.markdown(
                f'<div class="sp-card sp-card-tight">'
                f'<div style="display:flex;justify-content:space-between;margin-bottom:.4rem">'
                f'<b style="font-size:.88rem">{ui.esc(item["program"]["name"])} — '
                f'{ui.esc(item["program"]["university_name"])}</b>'
                f'<span style="font-size:.82rem;color:#475569">{gaps.get("ready", 0)} / '
                f'{gaps.get("required_total", 0)} ready</span></div>'
                + ui.progress_bar(ready, "green" if ready == 100 else "")
                + (f'<div style="margin-top:.5rem;display:flex;gap:.35rem;flex-wrap:wrap">'
                   + "".join(ui.pill(a["label"], "red" if a["status"] == "missing" else "amber")
                             for a in gaps.get("attention", []))
                   + "</div>" if gaps.get("attention") else "")
                + "</div>", unsafe_allow_html=True,
            )
        st.caption("StudyPath checks file presence, readability and extracted content only. "
                   "It does not verify the authenticity of certificates.")
