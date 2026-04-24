"""
Document Management — upload, view, and manage compliance documents.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.components import (
    app_header,
    glass_card,
    page_intro,
    require_auth,
    section_header,
    sidebar_nav,
    status_badge,
)
from frontend.api_client import delete_document, list_documents, upload_document

inject_css()
require_auth()
sidebar_nav()
app_header()
page_intro(
    "Document Management",
    "Upload the compliance sources that power retrieval, clean out old files, and keep the evidence base presentation-ready.",
    "Document hub",
)

# ── Upload Section ───────────────────────────────────────────────────────

section_header("Upload Documents", "📤", "Load the source material that the retrieval layer will index and search.")

st.markdown(
    """<div class="glass-card">
        <p style="color:#94a3b8; margin:0 0 1rem 0; font-size:0.9rem;">
            Upload compliance documents for AI-powered analysis.
            Supported: <strong>PDF, DOCX, TXT, CSV</strong> — Max 50 MB per file.
        </p>
    </div>""",
    unsafe_allow_html=True,
)

uploaded = st.file_uploader(
    "Drag & drop or browse files",
    type=["pdf", "docx", "txt", "csv"],
    accept_multiple_files=False,
    help="Upload HIPAA, SOC 2, FDA, GDPR, or other compliance documents",
)

if uploaded:
    col1, col2 = st.columns(2)
    with col1:
        doc_type = st.selectbox(
            "Document Type",
            ["HIPAA", "SOC2", "FDA", "GDPR", "ISO27001", "HITRUST", "OTHER"],
            help="Select the compliance framework",
        )
    with col2:
        classification = st.selectbox(
            "Classification",
            ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"],
            index=1,
            help="Document sensitivity level",
        )

    if st.button("⬆️  Upload & Process", use_container_width=True):
        try:
            with st.spinner("Uploading and queuing for processing..."):
                result = upload_document(uploaded, doc_type, {"classification": classification})
            st.success(f"Uploaded **{uploaded.name}** — Processing will start automatically.")
            st.rerun()
        except Exception as e:
            st.error(f"Upload failed: {e}")

# ── Document Library ─────────────────────────────────────────────────────

st.markdown("<br/>", unsafe_allow_html=True)
section_header("Document Library", "📚", "Review current files, processing state, and quick cleanup actions.")

try:
    data = list_documents()
    docs = data.get("items", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

    if not docs:
        st.markdown(
            """<div class="glass-card" style="text-align:center; padding:3rem;">
                <span style="font-size:3.5rem; display:block; margin-bottom:1rem;">📁</span>
                <h3 style="color:#f1f5f9; margin:0 0 0.5rem 0;">No documents yet</h3>
                <p style="color:#94a3b8; margin:0;">Upload your first compliance document above to get started.</p>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        st.caption(f"Showing {len(docs)} documents")

        for doc in docs:
            name = doc.get("filename", "Unknown")
            status = doc.get("status", "PENDING")
            doc_type_val = doc.get("compliance_category") or doc.get("document_type", "OTHER")
            doc_id = doc.get("id", "")
            created = doc.get("created_at", "")
            if created and "T" in created:
                created = created.split("T")[0]

            ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
            icon = {"pdf": "📕", "docx": "📘", "txt": "📝", "csv": "📊"}.get(ext, "📄")

            type_colors = {
                "HIPAA": "#3b82f6",
                "SOC2": "#a855f7",
                "FDA": "#14b8a6",
                "GDPR": "#f59e0b",
            }
            type_color = type_colors.get(doc_type_val, "#94a3b8")

            c_main, c_action = st.columns([5, 1])
            with c_main:
                st.markdown(
                    f"""<div class="doc-card">
                        <div class="doc-icon">{icon}</div>
                        <div class="doc-info" style="flex:1;">
                            <h4>{name}</h4>
                            <p>
                                <span style="background:{type_color}15; color:{type_color};
                                    border:1px solid {type_color}30; border-radius:8px;
                                    padding:0.1rem 0.5rem; font-size:0.7rem; font-weight:600;
                                    margin-right:0.5rem;">{doc_type_val}</span>
                                {status_badge(status)}
                                <span style="margin-left:0.5rem; color:#64748b;">📅 {created}</span>
                            </p>
                        </div>
                    </div>""",
                    unsafe_allow_html=True,
                )
            with c_action:
                if st.button("🗑️", key=f"del_{doc_id}", help=f"Delete {name}"):
                    try:
                        delete_document(doc_id)
                        st.success(f"Deleted **{name}**")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Delete failed: {e}")

except Exception as e:
    st.error(f"Could not load documents: {e}")
