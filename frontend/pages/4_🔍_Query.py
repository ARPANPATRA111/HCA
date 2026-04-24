"""
Query — Agentic RAG compliance Q&A with pre-defined demo questions.
"""

import streamlit as st

from frontend.styles import inject_css
from frontend.components import (
    app_header,
    confidence_display,
    page_intro,
    require_auth,
    section_header,
    sidebar_nav,
)
from frontend.api_client import (
    delete_query,
    get_query_history,
    list_documents,
    submit_feedback,
    submit_query,
)

inject_css()
require_auth()
sidebar_nav()
app_header()
page_intro(
    "Compliance Query Engine",
    "Run grounded questions against uploaded material, inspect evidence, and review confidence, support, and recent history from one screen.",
    "Evidence search",
)

st.session_state.setdefault("query_input_text", "")

try:
    docs_data = list_documents(page=1, page_size=100)
    doc_list = docs_data.get("items", []) if isinstance(docs_data, dict) else []
except Exception:
    doc_list = []


def _build_document_options(documents: list[dict]) -> dict[str, str]:
    options: dict[str, str] = {}
    for document in documents:
        label = document.get("filename", "Document")
        if label in options:
            label = f"{label} ({str(document.get('id', ''))[:8]})"
        options[label] = document.get("id", "")
    return options


doc_options = _build_document_options(doc_list)
dynamic_query_groups = [
    {
        "id": document.get("id", ""),
        "filename": document.get("filename", "Document"),
        "category": document.get("compliance_category", "OTHER"),
        "questions": document.get("suggested_questions", [])[:4],
    }
    for document in doc_list
    if document.get("status") in {"COMPLETED", "READY"} and document.get("suggested_questions")
]

category_icons = {
    "HIPAA": "🏥",
    "SOC2": "🔒",
    "GDPR": "🌍",
    "FDA": "💊",
}


def _select_query(question_text: str) -> None:
    st.session_state["query_input_text"] = question_text


def _clear_query_state() -> None:
    st.session_state["query_input_text"] = ""
    st.session_state.pop("last_query_result", None)
    st.session_state["query_flash_message"] = "Query input cleared."


def _delete_query_from_history(query_id: str) -> None:
    try:
        delete_query(query_id)
        current_result = st.session_state.get("last_query_result")
        if isinstance(current_result, dict) and current_result.get("query_id") == query_id:
            st.session_state.pop("last_query_result", None)
        st.session_state["query_flash_message"] = "Recent query deleted."
    except Exception as exc:
        st.session_state["query_flash_error"] = f"Delete failed: {exc}"


if st.session_state.get("query_flash_message"):
    st.success(st.session_state.pop("query_flash_message"))

if st.session_state.get("query_flash_error"):
    st.error(st.session_state.pop("query_flash_error"))


if dynamic_query_groups:
    section_header("Suggested From Your Documents", "🧭", "Questions pulled from your actual processed files so the answers stay document-backed.")
    st.markdown(
        """<p style="color:#94a3b8; font-size:0.88rem; margin-bottom:1rem;">
        These questions are generated automatically from your processed documents so you can start with
        evidence-backed prompts instead of generic templates.</p>""",
        unsafe_allow_html=True,
    )

    for index, group in enumerate(dynamic_query_groups[:6]):
        icon = category_icons.get(group["category"], "📄")
        with st.expander(f"{icon} {group['filename']}", expanded=index == 0):
            for question_text in group["questions"]:
                if st.button(
                    question_text,
                    key=f"dynamic_{group['id']}_{question_text}",
                    use_container_width=True,
                ):
                    _select_query(question_text)

    st.markdown("<br/>", unsafe_allow_html=True)

# ── Pre-defined Demo Queries ─────────────────────────────────────────────

DEMO_QUERIES = {
    "🏥 HIPAA": [
        "What are the HIPAA requirements for encrypting electronic protected health information (ePHI) at rest and in transit?",
        "What are the minimum necessary standard requirements under HIPAA for access to patient records?",
        "What are the HIPAA breach notification requirements and timelines?",
        "How does HIPAA define a Business Associate Agreement (BAA) and what must it contain?",
    ],
    "🔒 SOC 2": [
        "What are the five Trust Service Criteria in SOC 2 and how do they apply to healthcare data?",
        "What controls are required for SOC 2 Type II compliance regarding access management?",
        "How should change management processes be documented for SOC 2 compliance?",
        "What are the SOC 2 requirements for incident response and communication?",
    ],
    "🌍 GDPR": [
        "What are the data subject rights under GDPR and how do they apply to health data?",
        "What constitutes valid consent for processing health data under GDPR Article 9?",
        "What are the GDPR requirements for Data Protection Impact Assessments (DPIA)?",
        "How does GDPR define the right to erasure and what are the exceptions for health records?",
    ],
    "💊 FDA / GxP": [
        "What are the FDA 21 CFR Part 11 requirements for electronic records and signatures?",
        "What validation requirements exist for computerized systems under FDA GxP guidelines?",
        "What are the FDA requirements for audit trails in electronic systems?",
        "How does FDA Part 11 define the controls for open and closed systems?",
    ],
}

section_header("Quick Demo Queries", "⚡", "Fast sample prompts for live demos and smoke tests.")

st.markdown(
    """<p style="color:#94a3b8; font-size:0.88rem; margin-bottom:1rem;">
    Click any pre-defined query to instantly ask the AI. These work best with relevant compliance
    documents uploaded.</p>""",
    unsafe_allow_html=True,
)

demo_tabs = st.tabs(list(DEMO_QUERIES.keys()))
for tab, (category, queries) in zip(demo_tabs, DEMO_QUERIES.items()):
    with tab:
        for i, q in enumerate(queries):
            if st.button(q, key=f"demo_{category}_{i}", use_container_width=True):
                _select_query(q)

# ── Query Input ──────────────────────────────────────────────────────────

st.markdown("<br/>", unsafe_allow_html=True)
section_header("Ask a Question", "💬", "Type a custom compliance question and tune the retrieval options if you need to narrow the run.")

question = st.text_area(
    "Compliance Question",
    placeholder="e.g., What are the HIPAA requirements for patient data encryption at rest?",
    height=100,
    help="Ask any healthcare compliance question. The Agentic RAG pipeline will retrieve, verify, and generate an answer.",
    key="query_input_text",
)

# Optional filters in a collapsible section
with st.expander("⚙️ Advanced Options", expanded=False):
    col_o1, col_o2 = st.columns(2)
    with col_o1:
        top_k = st.slider(
            "Max evidence chunks (Top-K)",
            min_value=1, max_value=20, value=5,
            help="Number of document chunks retrieved for generating the answer. Higher = more context but slower.",
        )
        enable_reranking = st.toggle(
            "Cross-encoder reranking",
            value=True,
            help="Apply cross-encoder model to rerank retrieved chunks by relevance. Improves quality.",
        )
    with col_o2:
        enable_verification = st.toggle(
            "Self-RAG verification",
            value=True,
            help="Verify each claim in the answer against retrieved evidence. Reduces hallucinations.",
        )
        if doc_options:
            selected_docs = st.multiselect(
                "Filter to specific documents",
                options=list(doc_options.keys()),
                help="Restrict search to these documents only. Leave empty to search all.",
            )
        else:
            selected_docs = []
            st.caption("📂 Upload documents to enable document filtering")

col_ask, col_clear = st.columns([4, 1])
with col_ask:
    ask_clicked = st.button("🔍  Search & Analyze", use_container_width=True)
with col_clear:
    st.button("🗑️ Clear", use_container_width=True, on_click=_clear_query_state)

if ask_clicked and question:
    doc_ids = [doc_options[name] for name in selected_docs] if selected_docs else None

    with st.spinner("🔄 Running Agentic RAG pipeline — retrieving, verifying, generating..."):
        try:
            result = submit_query(
                question,
                document_ids=doc_ids,
                top_k=top_k,
                enable_reranking=enable_reranking,
                enable_verification=enable_verification,
            )
            st.session_state["last_query_result"] = result
        except Exception as e:
            st.error(f"Query failed: {e}")

# ── Display Result ───────────────────────────────────────────────────────

if "last_query_result" in st.session_state:
    result = st.session_state["last_query_result"]

    # The API returns a flat structure: query_id, question, answer, confidence, citations, verification, metadata
    st.markdown("<br/>", unsafe_allow_html=True)
    section_header("AI Response", "🤖", "The answer stays tied to citations, support signals, and pipeline metadata.")

    # Confidence + Risk metrics
    col1, col2, col3 = st.columns(3)
    with col1:
        score = result.get("confidence", {}).get("overall", 0.0)
        st.markdown(
            f"""<div class="glass-card" style="text-align:center; padding:1rem;">
                <p style="color:#94a3b8; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.05em; margin:0;">Confidence</p>
                {confidence_display(score)}
            </div>""",
            unsafe_allow_html=True,
        )
    with col2:
        risk = result.get("confidence", {}).get("risk_level", "N/A").upper()
        risk_colors = {"LOW": "#22c55e", "MEDIUM": "#f59e0b", "HIGH": "#ef4444", "CRITICAL": "#ef4444"}
        risk_color = risk_colors.get(risk, "#94a3b8")
        st.markdown(
            f"""<div class="glass-card" style="text-align:center; padding:1rem;">
                <p style="color:#94a3b8; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.05em; margin:0;">Risk Level</p>
                <p style="font-size:1.3rem; font-weight:700; color:{risk_color}; margin:0.5rem 0 0 0;">{risk}</p>
            </div>""",
            unsafe_allow_html=True,
        )
    with col3:
        citations_list = result.get("citations", [])
        st.markdown(
            f"""<div class="glass-card" style="text-align:center; padding:1rem;">
                <p style="color:#94a3b8; font-size:0.75rem; text-transform:uppercase; letter-spacing:0.05em; margin:0;">Citations</p>
                <p style="font-size:1.3rem; font-weight:700; color:#3b82f6; margin:0.5rem 0 0 0;">{len(citations_list)}</p>
            </div>""",
            unsafe_allow_html=True,
        )

    # Answer
    answer_text = result.get("answer", "No answer generated.")
    answer_source = result.get("metadata", {}).get("answer_source", "llm")
    if answer_source == "fallback":
        st.warning(
            "This answer was generated from retrieved evidence only because the external LLM was rate-limited during synthesis."
        )
    st.markdown(
        f'<div class="glass-card" style="line-height:1.7; font-size:0.95rem; white-space:pre-wrap;">{answer_text}</div>',
        unsafe_allow_html=True,
    )

    # Citations
    if citations_list:
        with st.expander(f"📝 Citations ({len(citations_list)})", expanded=True):
            for i, cite in enumerate(citations_list, 1):
                doc_id = cite.get("document_id", "Unknown")
                chunk_idx = cite.get("chunk_index", "?")
                relevance = cite.get("relevance_score", 0)
                excerpt = cite.get("text_excerpt", "")[:300]
                section = cite.get("section_title") or ""
                st.markdown(
                    f"""<div class="citation-block">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                            <strong style="color:#f1f5f9;">[{i}] Chunk {chunk_idx}{" — " + section if section else ""}</strong>
                            <span style="color:#3b82f6; font-size:0.8rem; font-weight:600;">
                                Relevance: {relevance:.0%}</span>
                        </div>
                        <p style="color:#94a3b8; margin:0; font-size:0.88rem; font-style:italic;">{excerpt}</p>
                    </div>""",
                    unsafe_allow_html=True,
                )

    # Self-RAG Verification
    verification = result.get("verification", {})
    if verification:
        support = verification.get("support_level", "unknown")
        hallucination = verification.get("hallucination_detected", False)
        v_color = "#22c55e" if support == "supported" else "#f59e0b" if support == "partially_supported" else "#ef4444"
        with st.expander("🔬 Verification Details"):
            vcol1, vcol2 = st.columns(2)
            with vcol1:
                st.markdown(f"**Support Level:** <span style='color:{v_color};font-weight:700;'>{support.upper()}</span>", unsafe_allow_html=True)
            with vcol2:
                h_color = "#ef4444" if hallucination else "#22c55e"
                h_text = "⚠ Detected" if hallucination else "✓ None detected"
                st.markdown(f"**Hallucination:** <span style='color:{h_color};'>{h_text}</span>", unsafe_allow_html=True)
            if verification.get("issues"):
                st.warning("Issues: " + "; ".join(verification["issues"]))

    # Metadata
    meta = result.get("metadata", {})
    if meta:
        with st.expander("📊 Pipeline Metadata"):
            mcol1, mcol2, mcol3 = st.columns(3)
            with mcol1:
                st.metric("Processing Time", f"{meta.get('processing_time_ms', 0):.0f} ms")
            with mcol2:
                st.metric("Chunks Used", meta.get("evidence_chunks_used", 0))
            with mcol3:
                st.metric("Domain", meta.get("domain", "N/A"))

    # Feedback
    st.markdown("<br/>", unsafe_allow_html=True)
    with st.expander("💬 Rate this Response"):
        fb_comment = st.text_area("Feedback comment", placeholder="Optional — tell us how we can improve...", height=80)
        fb_col1, fb_col2 = st.columns(2)
        with fb_col1:
            if st.button("👍 Helpful", use_container_width=True):
                try:
                    qid = result.get("query_id", "")
                    submit_feedback(qid, is_positive=True, comment=fb_comment)
                    st.success("Thank you for your feedback!")
                except Exception as e:
                    st.error(f"Feedback failed: {e}")
        with fb_col2:
            if st.button("👎 Not Helpful", use_container_width=True):
                try:
                    qid = result.get("query_id", "")
                    submit_feedback(qid, is_positive=False, comment=fb_comment)
                    st.success("Feedback recorded.")
                except Exception as e:
                    st.error(f"Feedback failed: {e}")

# ── Query History ────────────────────────────────────────────────────────

st.markdown("<br/>", unsafe_allow_html=True)
section_header("Recent Queries", "📜", "Keep the presentation list clean by deleting older runs directly from here.")

try:
    history = get_query_history(page=1)
    queries = history.get("items", []) if isinstance(history, dict) else (history if isinstance(history, list) else [])

    if not queries:
        st.markdown(
            """<div class="glass-card" style="text-align:center; padding:2rem;">
                <p style="color:#94a3b8; margin:0;">No queries yet. Ask your first question above!</p>
            </div>""",
            unsafe_allow_html=True,
        )
    else:
        for q in queries[:10]:
            query_id = q.get("id", "")
            question_text = q.get("question", "N/A")[:80]
            answer_text = q.get("answer", "N/A")[:200]
            cs = q.get("confidence_score", 0)
            created = q.get("created_at", "")
            if created and "T" in created:
                created = created.split("T")[0]

            history_col1, history_col2 = st.columns([6, 1])
            with history_col1:
                with st.expander(f"🔹 {question_text}..."):
                    st.markdown(f"**Answer:** {answer_text}...")
                    st.markdown(f"**Confidence:** {confidence_display(cs)}", unsafe_allow_html=True)
                    st.caption(f"Date: {created}")
            with history_col2:
                if st.button(
                    "Delete",
                    key=f"delete_query_{query_id}",
                    help="Delete this recent query",
                    use_container_width=True,
                ):
                    _delete_query_from_history(query_id)
                    st.rerun()

except Exception:
    st.markdown(
        """<div class="glass-card" style="text-align:center; padding:2rem;">
            <p style="color:#94a3b8; margin:0;">Query history will appear here after your first query.</p>
        </div>""",
        unsafe_allow_html=True,
    )
