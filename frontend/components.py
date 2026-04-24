"""
Shared UI components for the Streamlit frontend.
"""

from __future__ import annotations

from typing import Any, Optional

import streamlit as st


def metric_card(label: str, value: Any, icon: str = "📊", color: str = "blue"):
    """Render a themed metric card."""
    st.markdown(
        f"""<div class="metric-card metric-card-{color}">
            <span class="metric-icon">{icon}</span>
            <p class="metric-value">{value}</p>
            <p class="metric-label">{label}</p>
        </div>""",
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    """Return styled HTML for a status badge."""
    icons = {
        "COMPLETED": "✓",
        "READY": "✓",
        "PROCESSING": "⟳",
        "CHUNKING": "◌",
        "INDEXING": "◌",
        "FAILED": "✗",
        "PENDING": "◔",
        "GENERATING": "◌",
    }
    css_class = {
        "COMPLETED": "status-completed",
        "READY": "status-completed",
        "PROCESSING": "status-processing",
        "CHUNKING": "status-processing",
        "INDEXING": "status-processing",
        "FAILED": "status-failed",
        "PENDING": "status-pending",
        "GENERATING": "status-generating",
    }.get(status, "status-pending")
    icon = icons.get(status, "◔")
    return f'<span class="status-badge {css_class}">{icon} {status}</span>'


def confidence_display(score: float) -> str:
    """Return styled confidence display with meter."""
    pct = f"{score:.0%}"
    if score >= 0.8:
        cls = "confidence-high"
        fill_cls = "confidence-fill-high"
    elif score >= 0.5:
        cls = "confidence-medium"
        fill_cls = "confidence-fill-medium"
    else:
        cls = "confidence-low"
        fill_cls = "confidence-fill-low"
    return (
        f'<span class="{cls}">{pct}</span>'
        f'<div class="confidence-meter">'
        f'<div class="confidence-fill {fill_cls}" style="width: {score*100}%"></div>'
        f'</div>'
    )


def glass_card(content: str):
    """Wrap content in a glass card."""
    st.markdown(f'<div class="glass-card">{content}</div>', unsafe_allow_html=True)


def page_intro(title: str, subtitle: str, eyebrow: str = "Workspace"):
    """Render a page intro banner."""
    st.markdown(
        f"""<div class="page-intro">
            <p class="page-eyebrow">{eyebrow}</p>
            <h1 class="page-title">{title}</h1>
            <p class="page-subtitle">{subtitle}</p>
        </div>""",
        unsafe_allow_html=True,
    )


def section_header(title: str, icon: str = "", subtitle: Optional[str] = None):
    """Render a styled section header."""
    subtitle_html = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(
        f"""<div class="section-header">
            <span class="section-icon">{icon}</span>
            <div class="section-copy">
                <p class="section-eyebrow">Current section</p>
                <h2>{title}</h2>
                {subtitle_html}
            </div>
        </div>""",
        unsafe_allow_html=True,
    )


def health_status_bar(healthy: bool = True, message: str = "All systems operational"):
    """Render system health status bar."""
    if healthy:
        st.markdown(
            f"""<div class="health-bar">
                <div class="health-dot"></div>
                <span class="health-text">{message}</span>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"""<div class="health-bar health-bar-error">
                <div class="health-dot health-dot-error"></div>
                <span class="health-text health-text-error">{message}</span>
            </div>""",
            unsafe_allow_html=True,
        )


def app_header():
    """Render the application header."""
    user = st.session_state.get("user", {})
    role = user.get("role", "workspace").replace("_", " ")
    email = user.get("email", "session active")
    st.markdown(
        f"""<div class="app-header">
            <div class="app-header-copy">
                <p class="page-eyebrow">Healthcare Compliance Workspace</p>
                <p class="app-title">Enterprise Healthcare Compliance Analyzer</p>
                <p class="app-subtitle">Evidence-first review across uploaded documents, grounded question answering, and downloadable compliance reporting.</p>
            </div>
            <div class="app-header-meta">
                <span class="status-pill">{role}</span>
                <span class="status-pill soft">{email}</span>
            </div>
        </div>""",
        unsafe_allow_html=True,
    )


def require_auth():
    """Check if user is authenticated; try to restore from cookie if not."""
    if st.session_state.get("access_token"):
        return  # Already authenticated in this session

    # Try to restore token from browser cookie
    try:
        from extra_streamlit_components import CookieManager
        cm = CookieManager(key="ehca_restore_auth")
        token = cm.get("ehca_token")
        if token:
            st.session_state["access_token"] = token
            # Restore user profile from API
            try:
                from frontend.api_client import get_profile
                user = get_profile()
                st.session_state["user"] = user
                return  # Restored successfully
            except Exception:
                # Token expired or invalid — clear cookie
                cm.delete("ehca_token")
    except Exception:
        pass

    st.warning("🔒 Please log in to continue.")
    st.switch_page("pages/1_🔐_Login.py")
    st.stop()


def sidebar_nav():
    """Render sidebar navigation with user info."""
    with st.sidebar:
        st.markdown(
            """<div class="sidebar-brand">
                <span class="auth-logo">🏥</span>
                <p class="sidebar-brand-title">EHCA</p>
                <p class="sidebar-brand-copy">Compliance intelligence, document evidence, and reporting in one local workspace.</p>
            </div>""",
            unsafe_allow_html=True,
        )

        if "user" in st.session_state:
            user = st.session_state.user
            role = user.get("role", "N/A")
            st.markdown(
                f"""<div class="sidebar-user-card">
                    <strong>{user.get('full_name', 'User')}</strong>
                    <p>{user.get('email', '')}</p>
                    <span class="sidebar-role">{role}</span>
                </div>""",
                unsafe_allow_html=True,
            )

        st.markdown('<p class="sidebar-nav-caption">Move around</p>', unsafe_allow_html=True)

        nav_items = [
            ("Dashboard", "pages/2_📊_Dashboard.py", "📊"),
            ("Documents", "pages/3_📄_Documents.py", "📄"),
            ("Query", "pages/4_🔍_Query.py", "🔍"),
            ("Reports", "pages/5_📋_Reports.py", "📋"),
        ]

        current_role = st.session_state.get("user", {}).get("role", "")
        if current_role.upper() == "ADMIN":
            nav_items.append(("Admin", "pages/6_🛡️_Admin.py", "🛡️"))

        for label, page_path, icon in nav_items:
            if st.button(f"{icon} {label}", key=f"nav_{label.lower()}", use_container_width=True):
                st.switch_page(page_path)

        st.markdown(
            """<div class="sidebar-note">
                <strong>Quick note</strong>
                <p>Use Documents to load source files first, then move to Query for grounded answers and Reports for the downloadable summary.</p>
            </div>""",
            unsafe_allow_html=True,
        )

        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.clear()
            st.switch_page("pages/1_🔐_Login.py")
