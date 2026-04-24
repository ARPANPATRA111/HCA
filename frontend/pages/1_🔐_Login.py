"""
Login & Registration page — modern auth flow.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.api_client import login, register

inject_css()

# ── Cookie-based session restore ─────────────────────────────────────────
def _save_token_cookie(token: str):
    """Save access token to browser cookie for session persistence."""
    try:
        from extra_streamlit_components import CookieManager
        cm = CookieManager(key="ehca_login_save")
        from datetime import datetime, timedelta
        cm.set("ehca_token", token, expires_at=datetime.now() + timedelta(hours=8))
    except Exception:
        pass  # Cookie save is best-effort


# Redirect if already logged in
if "access_token" in st.session_state and st.session_state.get("access_token"):
    st.switch_page("pages/2_📊_Dashboard.py")

# ── Auth Header ──────────────────────────────────────────────────────────

st.markdown(
    """<div class="auth-card">
        <div class="auth-header">
            <span class="auth-logo">🏥</span>
            <div class="auth-title">EHCA Access Portal</div>
            <div class="auth-desc">Sign in to the local compliance workspace and continue with documents, evidence-backed queries, and report generation.</div>
        </div>
    </div>""",
    unsafe_allow_html=True,
)

st.markdown("<br/>", unsafe_allow_html=True)

# ── Auth Tabs ────────────────────────────────────────────────────────────

tab_login, tab_register = st.tabs(["🔑  Sign In", "✨  Create Account"])

with tab_login:
    st.markdown("<br/>", unsafe_allow_html=True)
    with st.form("login_form"):
        email = st.text_input(
            "Email Address",
            placeholder="admin@ehca.local",
            help="Enter your registered email address",
        )
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
        )

        st.markdown("<br/>", unsafe_allow_html=True)
        submitted = st.form_submit_button("🔐  Sign In", use_container_width=True)

        if submitted:
            if not email or not password:
                st.error("Please fill in all fields.")
            else:
                try:
                    with st.spinner("Authenticating..."):
                        result = login(email, password)
                    token = result["access_token"]
                    st.session_state["access_token"] = token
                    st.session_state["refresh_token"] = result["refresh_token"]
                    st.session_state["user"] = result["user"]
                    _save_token_cookie(token)
                    st.success(f"Welcome back, **{result['user'].get('full_name', '')}**!")
                    st.switch_page("pages/2_📊_Dashboard.py")
                except Exception as e:
                    error_msg = str(e)
                    if "401" in error_msg or "Invalid" in error_msg:
                        st.error("Invalid email or password. Please try again.")
                    elif "locked" in error_msg.lower():
                        st.error("Account locked due to too many failed attempts. Try again later.")
                    else:
                        st.error(f"Login failed: {error_msg}")

    # Demo credentials hint
    with st.expander("🔑 Demo Credentials"):
        st.markdown(
            """<div style="background:rgba(118,183,255,0.08); border:1px solid rgba(118,183,255,0.2);
                border-radius:8px; padding:1rem; font-size:0.85rem;">
                <strong>Admin Account</strong><br/>
                Email: <code>admin@ehca.local</code><br/>
                Password: <code>Admin@EHCA2024!</code>
            </div>""",
            unsafe_allow_html=True,
        )

with tab_register:
    st.markdown("<br/>", unsafe_allow_html=True)
    with st.form("register_form"):
        reg_full_name = st.text_input("Full Name", placeholder="Dr. Jane Smith")
        reg_email = st.text_input("Email Address", key="reg_email", placeholder="jane.smith@hospital.org")
        reg_org = st.text_input("Organization", placeholder="Memorial Hospital")
        col1, col2 = st.columns(2)
        with col1:
            reg_password = st.text_input("Password", type="password", key="reg_pass", placeholder="Min. 8 characters")
        with col2:
            reg_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")

        st.markdown(
            """<p style="font-size:0.75rem; color:#8ea3ae; margin:0.5rem 0;">
            Password must contain: 8+ characters, uppercase letter, digit, and special character</p>""",
            unsafe_allow_html=True,
        )
        st.markdown("<br/>", unsafe_allow_html=True)
        reg_submitted = st.form_submit_button("✨  Create Account", use_container_width=True)

        if reg_submitted:
            if not all([reg_full_name, reg_email, reg_org, reg_password]):
                st.error("Please fill in all fields.")
            elif reg_password != reg_confirm:
                st.error("Passwords do not match.")
            elif len(reg_password) < 8:
                st.error("Password must be at least 8 characters.")
            else:
                try:
                    with st.spinner("Creating your account..."):
                        result = register(reg_email, reg_password, reg_full_name, reg_org)
                    token = result["access_token"]
                    st.session_state["access_token"] = token
                    st.session_state["refresh_token"] = result["refresh_token"]
                    st.session_state["user"] = result["user"]
                    _save_token_cookie(token)
                    st.success("Account created successfully! 🎉")
                    st.switch_page("pages/2_📊_Dashboard.py")
                except Exception as e:
                    error_msg = str(e)
                    if "409" in error_msg or "already exists" in error_msg.lower():
                        st.error("An account with this email already exists.")
                    elif "password" in error_msg.lower():
                        st.error("Password doesn't meet requirements. Include uppercase, digit, and special character.")
                    else:
                        st.error(f"Registration failed: {error_msg}")
