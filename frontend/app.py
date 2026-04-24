"""
EHCA — Streamlit Frontend Entry Point
"""

import streamlit as st

st.set_page_config(
    page_title="Healthcare Compliance Analyzer",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

from frontend.styles import inject_css
from frontend.components import app_header, page_intro

inject_css()

# ── Hero Section ─────────────────────────────────────────────────────────

if "access_token" not in st.session_state:
    st.markdown(
        """<div class="hero-section">
            <p class="hero-eyebrow">Healthcare compliance command deck</p>
            <span style="font-size:4rem; display:block; margin-bottom:1rem;">🏥</span>
            <h1 class="hero-title">Healthcare Compliance<br/>Analyzer</h1>
            <p class="hero-subtitle">
                EHCA turns uploaded policy and regulatory documents into a navigable evidence workspace.
                Ask grounded questions, inspect citations, and turn the strongest findings into report-ready output.
            </p>
        </div>""",
        unsafe_allow_html=True,
    )

    # Feature cards
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">📄</span>
                <div class="feature-title">Document Ingestion</div>
                <div class="feature-desc">Upload HIPAA, SOC 2, FDA, and GDPR compliance documents.
                Automatic chunking, PII detection, and vector indexing.</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with col2:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">🔍</span>
                <div class="feature-title">Agentic RAG Queries</div>
                <div class="feature-desc">Ask compliance questions powered by iterative retrieval,
                query expansion, hybrid search, and LLM-based reranking.</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with col3:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">🛡️</span>
                <div class="feature-title">Self-Verification</div>
                <div class="feature-desc">Every response is verified for hallucinations with
                confidence scoring, citation tracking, and risk assessment.</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<br/>", unsafe_allow_html=True)

    col4, col5, col6 = st.columns(3)
    with col4:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">📊</span>
                <div class="feature-title">Compliance Reports</div>
                <div class="feature-desc">Generate gap analyses, risk assessments, and audit readiness
                reports with AI-driven insights.</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with col5:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">🔐</span>
                <div class="feature-title">Enterprise Security</div>
                <div class="feature-desc">Role-based access control, JWT authentication, tenant isolation,
                and complete audit logging.</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with col6:
        st.markdown(
            """<div class="feature-card">
                <span class="feature-icon">⚡</span>
                <div class="feature-title">Async Processing</div>
                <div class="feature-desc">Background document processing with Celery workers,
                real-time status tracking, and MinIO object storage.</div>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<br/>", unsafe_allow_html=True)

    # CTA
    _, center_col, _ = st.columns([1, 2, 1])
    with center_col:
        st.markdown(
            """<div style="text-align:center; padding:1.5rem 0;">
                <p style="color:#94a3b8; font-size:0.95rem;">
                    Get started by logging in or creating an account</p>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button("🔐  Log In / Register", use_container_width=True):
            st.switch_page("pages/1_🔐_Login.py")

else:
    # Logged-in landing
    app_header()
    user = st.session_state.get("user", {})
    name = user.get("full_name", "User")

    page_intro(
        f"Welcome back, {name}",
        "Pick up from the main workflow you need right now: load documents, run grounded questions, or generate a presentation-ready report.",
        "Workspace overview",
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(
            """<div class="feature-card" style="text-align:center;">
                <span class="feature-icon">📄</span>
                <div class="feature-title">Upload Documents</div>
                <div class="feature-desc">Add new compliance documents for analysis</div>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button("Go to Documents →", key="nav_docs", use_container_width=True):
            st.switch_page("pages/3_📄_Documents.py")
    with col2:
        st.markdown(
            """<div class="feature-card" style="text-align:center;">
                <span class="feature-icon">🔍</span>
                <div class="feature-title">Ask a Question</div>
                <div class="feature-desc">Query your compliance knowledge base</div>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button("Go to Query →", key="nav_query", use_container_width=True):
            st.switch_page("pages/4_🔍_Query.py")
    with col3:
        st.markdown(
            """<div class="feature-card" style="text-align:center;">
                <span class="feature-icon">📊</span>
                <div class="feature-title">Generate Reports</div>
                <div class="feature-desc">Create compliance analysis reports</div>
            </div>""",
            unsafe_allow_html=True,
        )
        if st.button("Go to Reports →", key="nav_reports", use_container_width=True):
            st.switch_page("pages/5_📋_Reports.py")
