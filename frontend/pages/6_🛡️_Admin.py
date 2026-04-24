"""
Admin panel — analytics, audit trail, system management.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.components import (
    app_header,
    metric_card,
    page_intro,
    require_auth,
    section_header,
    sidebar_nav,
)
from frontend.api_client import get_analytics, get_audit_logs

inject_css()
require_auth()
sidebar_nav()
app_header()
page_intro(
    "Admin Panel",
    "Review the top-line platform numbers and the audit trail without leaving the workspace shell.",
    "Admin view",
)

# Role check
user = st.session_state.get("user", {})
if user.get("role", "").upper() != "ADMIN":
    st.markdown(
        """<div class="glass-card" style="text-align:center; padding:3rem;">
            <span style="font-size:3rem; display:block; margin-bottom:1rem;">🔒</span>
            <h3 style="color:#ef4444; margin:0 0 0.5rem 0;">Access Denied</h3>
            <p style="color:#94a3b8; margin:0;">Admin role is required to access this page.</p>
        </div>""",
        unsafe_allow_html=True,
    )
    st.stop()

# ── Tabs ─────────────────────────────────────────────────────────────────

tab_analytics, tab_audit = st.tabs(["📈 Analytics", "📜 Audit Logs"])

# ── Analytics ────────────────────────────────────────────────────────────

with tab_analytics:
    try:
        data = get_analytics()

        section_header("System Overview", "📊", "Top-level counts across the tenant-scoped platform data.")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            metric_card("Users", data.get("total_users", 0), "👥", "blue")
        with c2:
            metric_card("Documents", data.get("total_documents", 0), "📄", "green")
        with c3:
            metric_card("Queries", data.get("total_queries", 0), "🔍", "purple")
        with c4:
            metric_card("Reports", data.get("total_reports", 0), "📊", "amber")

        st.markdown("<br/>", unsafe_allow_html=True)

        section_header("Performance", "⚡", "Quick indicators for confidence and recent throughput.")
        c5, c6, c7 = st.columns(3)
        with c5:
            avg = data.get("avg_confidence_score")
            metric_card("Avg Confidence", f"{avg:.0%}" if avg else "N/A", "🎯", "green")
        with c6:
            metric_card("Queries Today", data.get("queries_today", 0), "📈", "blue")
        with c7:
            metric_card("Docs This Week", data.get("documents_this_week", 0), "📂", "purple")

    except Exception as e:
        st.markdown(
            """<div class="glass-card" style="text-align:center; padding:2rem;">
                <p style="color:#94a3b8; margin:0;">Analytics data unavailable. Ensure the API server is running.</p>
            </div>""",
            unsafe_allow_html=True,
        )

# ── Audit Logs ───────────────────────────────────────────────────────────

with tab_audit:
    section_header("Audit Trail", "📜", "Recent activity records for review, debugging, and accountability checks.")

    try:
        data = get_audit_logs(page=1)
        logs = data.get("items", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

        if not logs:
            st.markdown(
                """<div class="glass-card" style="text-align:center; padding:2rem;">
                    <p style="color:#94a3b8; margin:0;">No audit entries recorded yet.</p>
                </div>""",
                unsafe_allow_html=True,
            )
        else:
            st.caption(f"Showing latest {len(logs)} entries")

            for log in logs:
                action = log.get("action", "N/A")
                created = log.get("created_at", "")
                if created and "T" in created:
                    created = created.replace("T", " ").split(".")[0]

                user_id = log.get("user_id", "N/A")
                resource = log.get("resource_type", "N/A")
                resource_id = log.get("resource_id", "")
                ip = log.get("ip_address", "N/A")

                action_icons = {
                    "LOGIN": "🔑",
                    "LOGOUT": "🚪",
                    "CREATE": "➕",
                    "UPDATE": "✏️",
                    "DELETE": "🗑️",
                    "QUERY": "🔍",
                    "UPLOAD": "📤",
                    "DOWNLOAD": "📥",
                }
                icon = action_icons.get(action.upper(), "📝") if action != "N/A" else "📝"

                with st.expander(f"{icon} {action} — {created}"):
                    col1, col2 = st.columns(2)
                    with col1:
                        st.markdown(f"**User ID:** `{user_id}`")
                        st.markdown(f"**IP Address:** `{ip}`")
                    with col2:
                        st.markdown(f"**Resource:** {resource}")
                        if resource_id:
                            st.markdown(f"**Resource ID:** `{resource_id}`")
                    details = log.get("details")
                    if details:
                        st.json(details)

    except Exception as e:
        st.error(f"Failed to load audit logs: {e}")
