"""Shared Streamlit styles for the EHCA frontend."""

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Space+Grotesk:wght@400;500;700&display=swap');

:root {
    --bg-top: #07131c;
    --bg-bottom: #0f2631;
    --panel: rgba(14, 35, 47, 0.78);
    --panel-strong: rgba(16, 44, 58, 0.96);
    --panel-soft: rgba(11, 27, 37, 0.72);
    --border: rgba(154, 186, 198, 0.18);
    --border-strong: rgba(154, 186, 198, 0.34);
    --text-primary: #f7f4ec;
    --text-secondary: #c7d2d9;
    --text-muted: #8ea3ae;
    --accent-sky: #76b7ff;
    --accent-teal: #38c8bb;
    --accent-amber: #ffbc68;
    --accent-coral: #ff7e5f;
    --accent-lime: #9dd97c;
    --shadow-soft: 0 18px 44px rgba(0, 0, 0, 0.24);
    --shadow-strong: 0 26px 64px rgba(0, 0, 0, 0.32);
    --radius-sm: 14px;
    --radius-md: 20px;
    --radius-lg: 28px;
}

.stApp {
    background:
        radial-gradient(circle at top left, rgba(118, 183, 255, 0.14), transparent 32%),
        radial-gradient(circle at 85% 15%, rgba(56, 200, 187, 0.11), transparent 28%),
        radial-gradient(circle at 50% 100%, rgba(255, 188, 104, 0.09), transparent 35%),
        linear-gradient(180deg, var(--bg-top) 0%, var(--bg-bottom) 100%);
    color: var(--text-primary);
    font-family: 'Space Grotesk', sans-serif;
}

.stApp::before {
    content: '';
    position: fixed;
    inset: 0;
    background-image:
        linear-gradient(rgba(255, 255, 255, 0.02) 1px, transparent 1px),
        linear-gradient(90deg, rgba(255, 255, 255, 0.02) 1px, transparent 1px);
    background-size: 38px 38px;
    mask-image: radial-gradient(circle at center, black 35%, transparent 85%);
    pointer-events: none;
    z-index: 0;
}

.main .block-container {
    max-width: 1180px;
    padding-top: 1.6rem;
    padding-bottom: 4rem;
}

h1, h2, h3 {
    font-family: 'Fraunces', serif;
    color: var(--text-primary);
    letter-spacing: -0.03em;
}

p, li, label, span {
    font-family: 'Space Grotesk', sans-serif;
}

.glass-card,
.feature-card,
.metric-card,
.doc-card,
.auth-card,
.hero-section,
.app-header,
.page-intro {
    animation: ehca-rise 0.5s ease both;
}

@keyframes ehca-rise {
    from {
        opacity: 0;
        transform: translateY(14px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

.glass-card,
.feature-card,
.doc-card,
.auth-card,
.page-intro,
.app-header {
    position: relative;
    overflow: hidden;
    border-radius: var(--radius-lg);
    border: 1px solid var(--border);
    background: linear-gradient(180deg, rgba(17, 39, 53, 0.9) 0%, rgba(10, 28, 37, 0.88) 100%);
    box-shadow: var(--shadow-soft);
}

.glass-card::before,
.feature-card::before,
.doc-card::before,
.auth-card::before,
.page-intro::before,
.app-header::before {
    content: '';
    position: absolute;
    inset: 0 auto auto 0;
    width: 100%;
    height: 2px;
    background: linear-gradient(90deg, var(--accent-sky), var(--accent-teal), var(--accent-amber));
    opacity: 0.88;
}

.glass-card {
    padding: 1.35rem 1.45rem;
    margin-bottom: 1rem;
}

.feature-card {
    height: 100%;
    padding: 1.45rem;
    transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
}

.feature-card:hover,
.doc-card:hover,
.metric-card:hover,
.glass-card:hover {
    transform: translateY(-4px);
    border-color: var(--border-strong);
    box-shadow: var(--shadow-strong);
}

.feature-icon {
    display: inline-flex;
    width: 3rem;
    height: 3rem;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    background: rgba(118, 183, 255, 0.14);
    border: 1px solid rgba(118, 183, 255, 0.24);
    font-size: 1.35rem;
    margin-bottom: 0.9rem;
}

.feature-title {
    color: var(--text-primary);
    font-family: 'Fraunces', serif;
    font-size: 1.18rem;
    margin-bottom: 0.45rem;
}

.feature-desc {
    color: var(--text-secondary);
    font-size: 0.92rem;
    line-height: 1.65;
}

.metric-card {
    position: relative;
    overflow: hidden;
    border-radius: var(--radius-md);
    border: 1px solid var(--border);
    background: linear-gradient(180deg, rgba(14, 32, 42, 0.92) 0%, rgba(8, 22, 29, 0.92) 100%);
    padding: 1.4rem 1rem 1.2rem;
    box-shadow: var(--shadow-soft);
    text-align: left;
    transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.metric-card::after {
    content: '';
    position: absolute;
    left: 1rem;
    right: 1rem;
    bottom: 0.85rem;
    height: 4px;
    border-radius: 999px;
    opacity: 0.92;
}

.metric-card-blue::after {
    background: linear-gradient(90deg, var(--accent-sky), var(--accent-teal));
}

.metric-card-green::after {
    background: linear-gradient(90deg, var(--accent-lime), var(--accent-teal));
}

.metric-card-purple::after {
    background: linear-gradient(90deg, var(--accent-coral), var(--accent-amber));
}

.metric-card-amber::after {
    background: linear-gradient(90deg, var(--accent-amber), var(--accent-coral));
}

.metric-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.85rem;
    height: 2.85rem;
    border-radius: 16px;
    margin-bottom: 0.9rem;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    font-size: 1.25rem;
}

.metric-value {
    margin: 0;
    font-family: 'Fraunces', serif;
    font-size: 2.15rem;
    color: var(--text-primary);
    line-height: 1.05;
}

.metric-label {
    margin: 0.25rem 0 1rem;
    color: var(--text-muted);
    font-size: 0.76rem;
    text-transform: uppercase;
    letter-spacing: 0.14em;
}

.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.32rem 0.82rem;
    border-radius: 999px;
    font-size: 0.7rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    text-transform: uppercase;
}

.status-completed {
    color: var(--accent-lime);
    background: rgba(157, 217, 124, 0.12);
    border: 1px solid rgba(157, 217, 124, 0.22);
}

.status-processing,
.status-generating {
    color: var(--accent-sky);
    background: rgba(118, 183, 255, 0.12);
    border: 1px solid rgba(118, 183, 255, 0.22);
}

.status-failed {
    color: var(--accent-coral);
    background: rgba(255, 126, 95, 0.12);
    border: 1px solid rgba(255, 126, 95, 0.24);
}

.status-pending {
    color: var(--text-secondary);
    background: rgba(199, 210, 217, 0.1);
    border: 1px solid rgba(199, 210, 217, 0.18);
}

.confidence-high {
    color: var(--accent-lime);
    font-weight: 700;
}

.confidence-medium {
    color: var(--accent-amber);
    font-weight: 700;
}

.confidence-low {
    color: var(--accent-coral);
    font-weight: 700;
}

.confidence-meter {
    width: 100%;
    height: 0.45rem;
    margin-top: 0.55rem;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.08);
    overflow: hidden;
}

.confidence-fill {
    height: 100%;
    border-radius: 999px;
}

.confidence-fill-high {
    background: linear-gradient(90deg, var(--accent-lime), var(--accent-teal));
}

.confidence-fill-medium {
    background: linear-gradient(90deg, var(--accent-amber), var(--accent-sky));
}

.confidence-fill-low {
    background: linear-gradient(90deg, var(--accent-coral), var(--accent-amber));
}

.citation-block {
    margin: 0.9rem 0;
    padding: 1rem 1.15rem;
    border-left: 3px solid var(--accent-teal);
    border-radius: 0 18px 18px 0;
    background: rgba(56, 200, 187, 0.08);
}

.doc-card {
    display: flex;
    gap: 1rem;
    align-items: center;
    padding: 1rem 1.15rem;
}

.doc-icon {
    display: inline-flex;
    width: 3.2rem;
    height: 3.2rem;
    align-items: center;
    justify-content: center;
    border-radius: 18px;
    background: rgba(255, 255, 255, 0.05);
    border: 1px solid rgba(255, 255, 255, 0.08);
    font-size: 1.45rem;
}

.doc-info h4 {
    margin: 0 0 0.35rem 0;
    font-size: 1.02rem;
    color: var(--text-primary);
}

.doc-info p {
    margin: 0;
    color: var(--text-secondary);
}

.app-header {
    display: flex;
    justify-content: space-between;
    gap: 1rem;
    padding: 1.35rem 1.5rem;
    margin-bottom: 1rem;
}

.app-header-copy {
    max-width: 46rem;
}

.app-title {
    margin: 0;
    font-family: 'Fraunces', serif;
    font-size: 1.65rem;
    line-height: 1.05;
}

.app-subtitle {
    margin: 0.45rem 0 0 0;
    color: var(--text-secondary);
    font-size: 0.92rem;
    line-height: 1.6;
}

.app-header-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 0.55rem;
    align-items: flex-start;
    justify-content: flex-end;
}

.status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    padding: 0.45rem 0.75rem;
    border-radius: 999px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(255, 255, 255, 0.06);
    color: var(--text-primary);
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

.status-pill.soft {
    color: var(--text-secondary);
}

.hero-section,
.page-intro,
.auth-card {
    padding: 2rem 2.1rem;
    margin-bottom: 1.35rem;
}

.hero-section {
    text-align: center;
}

.hero-eyebrow,
.page-eyebrow,
.section-eyebrow {
    margin: 0 0 0.65rem 0;
    color: var(--accent-amber);
    font-size: 0.76rem;
    font-weight: 700;
    letter-spacing: 0.18em;
    text-transform: uppercase;
}

.hero-title,
.page-title {
    margin: 0;
    font-family: 'Fraunces', serif;
    font-size: clamp(2.2rem, 4vw, 3.9rem);
    line-height: 0.98;
}

.page-title {
    font-size: clamp(2rem, 3vw, 2.9rem);
}

.hero-subtitle,
.page-subtitle {
    max-width: 46rem;
    margin: 0.95rem auto 0;
    color: var(--text-secondary);
    font-size: 1rem;
    line-height: 1.78;
}

.auth-header {
    text-align: left;
}

.auth-logo {
    display: inline-flex;
    width: 3.5rem;
    height: 3.5rem;
    align-items: center;
    justify-content: center;
    border-radius: 20px;
    background: rgba(118, 183, 255, 0.14);
    border: 1px solid rgba(118, 183, 255, 0.24);
    font-size: 1.55rem;
}

.auth-title {
    margin-top: 1rem;
    font-family: 'Fraunces', serif;
    font-size: 2rem;
    color: var(--text-primary);
}

.auth-desc {
    margin-top: 0.35rem;
    color: var(--text-secondary);
    line-height: 1.65;
}

.section-header {
    display: flex;
    align-items: center;
    gap: 0.9rem;
    margin: 1.4rem 0 0.85rem;
}

.section-icon {
    display: inline-flex;
    width: 2.7rem;
    height: 2.7rem;
    align-items: center;
    justify-content: center;
    border-radius: 16px;
    background: rgba(118, 183, 255, 0.12);
    border: 1px solid rgba(118, 183, 255, 0.2);
    font-size: 1.1rem;
}

.section-header h2 {
    margin: 0;
    font-size: 1.35rem;
}

.section-copy {
    min-width: 0;
}

.section-copy p {
    margin: 0.2rem 0 0 0;
    color: var(--text-muted);
    font-size: 0.86rem;
}

.health-bar {
    display: flex;
    align-items: center;
    gap: 0.7rem;
    padding: 0.85rem 1rem;
    margin-bottom: 1rem;
    border-radius: 18px;
    border: 1px solid rgba(157, 217, 124, 0.2);
    background: rgba(157, 217, 124, 0.08);
}

.health-bar-error {
    border-color: rgba(255, 126, 95, 0.24);
    background: rgba(255, 126, 95, 0.08);
}

.health-dot {
    width: 0.7rem;
    height: 0.7rem;
    border-radius: 50%;
    background: var(--accent-lime);
    box-shadow: 0 0 0 0 rgba(157, 217, 124, 0.45);
    animation: ehca-pulse 1.8s infinite;
}

.health-dot-error {
    background: var(--accent-coral);
    box-shadow: none;
    animation: none;
}

.health-text {
    color: var(--text-primary);
    font-size: 0.9rem;
}

.health-text-error {
    color: var(--text-secondary);
}

@keyframes ehca-pulse {
    0% { box-shadow: 0 0 0 0 rgba(157, 217, 124, 0.45); }
    70% { box-shadow: 0 0 0 10px rgba(157, 217, 124, 0); }
    100% { box-shadow: 0 0 0 0 rgba(157, 217, 124, 0); }
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg, rgba(8, 18, 25, 0.96) 0%, rgba(10, 30, 39, 0.96) 100%);
    border-right: 1px solid rgba(255, 255, 255, 0.06);
}

[data-testid="stSidebar"] .block-container {
    padding-top: 1.1rem;
}

[data-testid="stSidebarNav"],
[data-testid="stSidebarNavSeparator"] {
    display: none !important;
}

.sidebar-brand,
.sidebar-user-card,
.sidebar-note {
    padding: 1rem 1rem 0.95rem;
    margin-bottom: 0.9rem;
    border-radius: 20px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(255, 255, 255, 0.04);
}

.sidebar-brand-title {
    margin: 0.8rem 0 0 0;
    font-family: 'Fraunces', serif;
    font-size: 1.2rem;
    color: var(--text-primary);
}

.sidebar-brand-copy,
.sidebar-user-card p,
.sidebar-note p {
    margin: 0.3rem 0 0 0;
    color: var(--text-secondary);
    font-size: 0.82rem;
    line-height: 1.6;
}

.sidebar-role {
    display: inline-flex;
    margin-top: 0.7rem;
    padding: 0.3rem 0.65rem;
    border-radius: 999px;
    font-size: 0.68rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    font-weight: 700;
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(255, 255, 255, 0.05);
    color: var(--text-primary);
}

.sidebar-nav-caption {
    margin: 1rem 0 0.5rem;
    color: var(--text-muted);
    font-size: 0.72rem;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    font-weight: 700;
}

.stButton > button,
.stFormSubmitButton > button,
[data-testid="stSidebar"] .stButton > button,
.stLinkButton > a {
    border-radius: 16px !important;
    border: 1px solid rgba(255, 255, 255, 0.09) !important;
    background: linear-gradient(135deg, rgba(118, 183, 255, 0.18) 0%, rgba(56, 200, 187, 0.18) 100%) !important;
    color: var(--text-primary) !important;
    font-weight: 700 !important;
    letter-spacing: 0.01em;
    box-shadow: none !important;
    transition: transform 0.2s ease, border-color 0.2s ease, background 0.2s ease !important;
}

.stButton > button:hover,
.stFormSubmitButton > button:hover,
[data-testid="stSidebar"] .stButton > button:hover,
.stLinkButton > a:hover {
    transform: translateY(-2px);
    border-color: rgba(255, 255, 255, 0.18) !important;
    background: linear-gradient(135deg, rgba(118, 183, 255, 0.28) 0%, rgba(56, 200, 187, 0.28) 100%) !important;
}

.stTextInput > div > div > input,
.stTextArea textarea,
.stSelectbox [data-baseweb="select"],
.stMultiSelect [data-baseweb="select"] {
    border-radius: 16px !important;
    border: 1px solid rgba(255, 255, 255, 0.09) !important;
    background: rgba(8, 23, 31, 0.94) !important;
    color: var(--text-primary) !important;
}

.stTextArea textarea {
    min-height: 7rem !important;
}

.stTabs [data-baseweb="tab-list"] {
    gap: 0.35rem;
    padding: 0.35rem;
    border-radius: 18px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    background: rgba(8, 23, 31, 0.78);
}

.stTabs [data-baseweb="tab"] {
    border-radius: 14px;
    padding: 0.55rem 1rem;
    color: var(--text-secondary);
}

.stTabs [aria-selected="true"] {
    background: rgba(118, 183, 255, 0.18) !important;
    color: var(--text-primary) !important;
}

.streamlit-expanderHeader {
    border-radius: 18px !important;
    border: 1px solid rgba(255, 255, 255, 0.08) !important;
    background: rgba(10, 28, 37, 0.78) !important;
    color: var(--text-primary) !important;
}

[data-testid="stFileUploader"] {
    border-radius: 22px;
    border: 2px dashed rgba(118, 183, 255, 0.25);
    background: rgba(8, 23, 31, 0.6);
}

[data-testid="stMetric"] {
    background: rgba(11, 27, 37, 0.65);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 18px;
    padding: 0.7rem 0.85rem;
}

[data-testid="stNotification"] {
    border-radius: 18px;
}

@media (max-width: 900px) {
    .main .block-container {
        padding-left: 1rem;
        padding-right: 1rem;
    }

    .app-header {
        flex-direction: column;
    }

    .app-header-meta {
        justify-content: flex-start;
    }

    .hero-section,
    .page-intro,
    .auth-card,
    .glass-card,
    .feature-card,
    .doc-card {
        padding-left: 1.1rem;
        padding-right: 1.1rem;
    }
}
</style>
"""


def inject_css() -> None:
    import streamlit as st

    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
