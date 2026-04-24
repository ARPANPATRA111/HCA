"""
Dashboard — system health and analytics overview.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.components import (
    app_header,
    health_status_bar,
    metric_card,
    page_intro,
    require_auth,
    section_header,
    sidebar_nav,
)
from frontend.api_client import get_analytics, health_check

inject_css()
require_auth()
sidebar_nav()
app_header()
page_intro(
    "Dashboard",
    "Track service health, activity volume, and the fastest jump points into the rest of the workspace.",
    "Control room",
)

# ── System Health ────────────────────────────────────────────────────────

try:
    health = health_check()
    is_healthy = health.get("status") == "healthy"
    db_status = health.get("services", {}).get("database", "unknown")
    redis_status = health.get("services", {}).get("redis", "unknown")
    uptime = health.get("uptime_seconds", 0)

    if is_healthy:
        health_status_bar(True, f"All systems operational  ·  DB: {db_status}  ·  Redis: {redis_status}  ·  Uptime: {uptime:.0f}s")
    else:
        health_status_bar(False, f"System degraded  ·  DB: {db_status}  ·  Redis: {redis_status}")
except Exception:
    health_status_bar(False, "Cannot reach API server")

# ── Quick Actions ────────────────────────────────────────────────────────

col1, col2, col3 = st.columns(3)
with col1:
    if st.button("📄 Upload Document", use_container_width=True):
        st.switch_page("pages/3_📄_Documents.py")
with col2:
    if st.button("🔍 New Query", use_container_width=True):
        st.switch_page("pages/4_🔍_Query.py")
with col3:
    if st.button("📊 Generate Report", use_container_width=True):
        st.switch_page("pages/5_📋_Reports.py")

st.markdown("<br/>", unsafe_allow_html=True)

# ── Analytics ────────────────────────────────────────────────────────────

try:
    data = get_analytics()

    section_header("Overview Metrics", "📈", "Current counts across the main platform entities.")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        metric_card("Documents", data.get("total_documents", 0), "📄", "blue")
    with c2:
        metric_card("Queries", data.get("total_queries", 0), "🔍", "purple")
    with c3:
        metric_card("Users", data.get("total_users", 0), "👥", "green")
    with c4:
        metric_card("Reports", data.get("total_reports", 0), "📊", "amber")

    st.markdown("<br/>", unsafe_allow_html=True)

    section_header("Performance", "⚡", "A quick read on output quality and recent activity.")

    c5, c6, c7 = st.columns(3)
    with c5:
        avg = data.get("avg_confidence_score")
        metric_card("Avg Confidence", f"{avg:.0%}" if avg else "N/A", "🎯", "green")
    with c6:
        metric_card("Queries Today", data.get("queries_today", 0), "📈", "blue")
    with c7:
        metric_card("Docs This Week", data.get("documents_this_week", 0), "📂", "purple")

except Exception as e:
    st.markdown("<br/>", unsafe_allow_html=True)
    st.markdown(
        """<div class="glass-card" style="text-align:center; padding:3rem;">
            <span style="font-size:3rem; display:block; margin-bottom:1rem;">📊</span>
            <h3 style="color:#f1f5f9; margin-bottom:0.5rem;">Analytics Dashboard</h3>
            <p style="color:#94a3b8;">Upload documents and run queries to see analytics here.<br/>
            Admin role may be required for full analytics access.</p>
        </div>""",
        unsafe_allow_html=True,
    )

# ── Getting Started Guide ────────────────────────────────────────────────

st.markdown("<br/>", unsafe_allow_html=True)
section_header("Getting Started", "🚀", "The shortest path from an empty workspace to a grounded compliance answer.")

st.markdown(
    """<div class="glass-card">
        <div style="display:grid; grid-template-columns:auto 1fr; gap:1rem 1.25rem; align-items:start;">
            <span style="font-size:1.5rem; background:rgba(59,130,246,0.1); width:40px; height:40px;
                border-radius:50%; display:flex; align-items:center; justify-content:center;">1</span>
            <div>
                <strong style="color:#f1f5f9;">Upload Compliance Documents</strong>
                <p style="color:#94a3b8; margin:0.25rem 0 0 0; font-size:0.88rem;">
                    Go to Documents page and upload HIPAA, SOC 2, FDA, or GDPR files (PDF, DOCX, TXT)</p>
            </div>
            <span style="font-size:1.5rem; background:rgba(168,85,247,0.1); width:40px; height:40px;
                border-radius:50%; display:flex; align-items:center; justify-content:center;">2</span>
            <div>
                <strong style="color:#f1f5f9;">Ask Compliance Questions</strong>
                <p style="color:#94a3b8; margin:0.25rem 0 0 0; font-size:0.88rem;">
                    Use the Query page to ask questions — the Agentic RAG pipeline retrieves, verifies, and generates answers</p>
            </div>
            <span style="font-size:1.5rem; background:rgba(34,197,94,0.1); width:40px; height:40px;
                border-radius:50%; display:flex; align-items:center; justify-content:center;">3</span>
            <div>
                <strong style="color:#f1f5f9;">Generate Reports</strong>
                <p style="color:#94a3b8; margin:0.25rem 0 0 0; font-size:0.88rem;">
                    Create compliance summaries, risk assessments, and gap analyses from your document base</p>
            </div>
        </div>
    </div>""",
    unsafe_allow_html=True,
)
