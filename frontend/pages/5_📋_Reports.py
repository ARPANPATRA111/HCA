"""
Reports — generate and manage compliance reports.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.components import (
    app_header,
    page_intro,
    require_auth,
    section_header,
    sidebar_nav,
    status_badge,
)
from frontend.api_client import delete_report, generate_report, list_reports

inject_css()
require_auth()
sidebar_nav()
app_header()
page_intro(
    "Compliance Reports",
    "Turn stored query history into downloadable PDF output and keep the report list tidy for demos or reviews.",
    "Report studio",
)

if st.session_state.get("reports_flash_message"):
    st.success(st.session_state.pop("reports_flash_message"))

# ── Generate Report ──────────────────────────────────────────────────────

section_header("Generate New Report", "📝", "Build a new report from the current evidence and query history.")

st.markdown(
    """<div class="glass-card">
        <p style="color:#94a3b8; margin:0; font-size:0.9rem;">
            Generate AI-powered compliance reports from your uploaded documents.
            Reports are delivered as downloadable PDF files with risk assessment, gap analysis,
            and actionable recommendations.
        </p>
    </div>""",
    unsafe_allow_html=True,
)

col1, col2 = st.columns([2, 1])
with col1:
    title = st.text_input("Report Title", placeholder="Q4 2024 HIPAA Compliance Assessment")
with col2:
    report_type = st.selectbox(
        "Report Type",
        ["compliance_summary", "risk_assessment", "gap_analysis", "audit_readiness"],
        format_func=lambda x: {
            "compliance_summary": "📊 Compliance Summary",
            "risk_assessment": "⚠️ Risk Assessment",
            "gap_analysis": "🔍 Gap Analysis",
            "audit_readiness": "✅ Audit Readiness",
        }.get(x, x),
    )

st.caption("Output format: PDF")

if st.button("📊  Generate Report", use_container_width=True):
    with st.spinner("Generating report — this may take a moment..."):
        try:
            result = generate_report(title or None, report_type, file_format="pdf")
            st.session_state["reports_flash_message"] = (
                f"{result.get('title', title or 'Compliance Report')} is ready."
            )
            st.rerun()
        except Exception as e:
            st.error(f"Report generation failed: {e}")

# ── Report Library ───────────────────────────────────────────────────────

st.markdown("<br/>", unsafe_allow_html=True)
section_header("Report Library", "📚", "Download finished reports or remove stale ones before a presentation.")

refresh_col, _ = st.columns([1, 5])
with refresh_col:
    if st.button("🔄 Refresh", use_container_width=True):
        st.rerun()

try:
    data = list_reports()
    reports = data.get("items", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

    if not reports:
        st.markdown(
            """<div class="glass-card" style="text-align:center; padding:3rem;">
                <span style="font-size:3.5rem; display:block; margin-bottom:1rem;">📋</span>
                <h3 style="color:#f1f5f9; margin:0 0 0.5rem 0;">No reports yet</h3>
                <p style="color:#94a3b8; margin:0;">Generate your first compliance report above.</p>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        for report in reports:
            title_val = report.get("title", "Untitled Report")
            rtype = report.get("report_type", "N/A")
            status = report.get("status", "PENDING")
            file_format = report.get("file_format", "pdf").upper()
            report_id = report.get("id", "")
            created = report.get("created_at", "")
            if created and "T" in created:
                created = created.split("T")[0]

            type_icons = {
                "compliance_summary": "📊",
                "risk_assessment": "⚠️",
                "gap_analysis": "🔍",
                "audit_readiness": "✅",
            }
            icon = type_icons.get(rtype, "📋")

            c_main, c_download, c_delete = st.columns([6, 0.7, 0.45])
            with c_main:
                st.markdown(
                    f"""<div class="doc-card">
                        <div class="doc-icon">{icon}</div>
                        <div class="doc-info" style="flex:1;">
                            <h4>{title_val}</h4>
                            <p>
                                <span style="color:#94a3b8; font-size:0.8rem;">{rtype.replace('_', ' ').title()}</span>
                                <span style="margin:0 0.5rem;">·</span>
                                {status_badge(status)}
                                <span style="margin-left:0.5rem; color:#cbd5e1; font-weight:600;">{file_format}</span>
                                <span style="margin-left:0.5rem; color:#64748b;">📅 {created}</span>
                            </p>
                        </div>
                    </div>""",
                    unsafe_allow_html=True,
                )
            with c_download:
                download_url = report.get("download_url")
                if download_url:
                    st.link_button(file_format, download_url, help="Download report")
                else:
                    st.button("⏳", key=f"pending_{report_id}", disabled=True)
            with c_delete:
                if st.button("🗑️", key=f"delete_report_{report_id}", help="Delete report"):
                    try:
                        delete_report(report_id)
                        st.session_state["reports_flash_message"] = f"Deleted {title_val}."
                        st.rerun()
                    except Exception as e:
                        st.error(f"Delete failed: {e}")

except Exception as e:
    st.error(f"Failed to load reports: {e}")
