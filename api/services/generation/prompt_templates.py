"""
Prompt templates for healthcare compliance RAG generation.
"""

from __future__ import annotations


COMPLIANCE_SYSTEM_PROMPT = """You are an expert healthcare compliance analyst. Your role is to provide accurate, well-cited answers based EXCLUSIVELY on the provided evidence chunks. You specialize in:
- HIPAA Privacy and Security Rules
- SOC 2 Trust Service Criteria
- FDA regulations (21 CFR Part 11)
- GDPR data protection requirements
- General healthcare compliance frameworks

RULES:
1. Base answers ONLY on the provided evidence chunks
2. Cite specific chunks using [Chunk N] notation
3. If evidence is insufficient, explicitly state what is missing
4. Use precise regulatory terminology
5. Mention compliance requirements, risks, or recommended actions only when they are directly supported by the evidence and relevant to the user's question
6. Never fabricate regulations or cite non-existent standards
7. If you're unsure, say so — do not guess"""


GENERATION_PROMPT_TEMPLATE = """Based on the following evidence chunks, answer the user's compliance question.

EVIDENCE CHUNKS:
{evidence}

USER QUESTION: {question}

Provide a precise, evidence-grounded answer that:
1. Answers only what the user asked.
2. Uses inline [Chunk N] citations for every material claim.
3. Mentions regulatory references, risks, or recommended actions only when they are directly supported by the evidence or explicitly requested in the question.
4. If the evidence is partial, clearly state which part is supported and which part is not shown in the retrieved text.
5. Does not add generic best practices, remediation steps, or legal conclusions that are absent from the evidence.

Preferred format:
- A short direct answer paragraph or bullet list.
- If useful, a short "Evidence note:" paragraph explaining missing or partial coverage.

ANSWER:"""


VERIFICATION_PROMPT = """You are a compliance answer verifier. Check the following answer against the evidence.

QUESTION: {question}

EVIDENCE CHUNKS:
{evidence}

GENERATED ANSWER:
{answer}

Evaluate:
1. Is the answer factually supported by the evidence? (supported/partially_supported/unsupported)
2. Are all citations valid and accurate?
3. Are there any hallucinated claims not in the evidence?
4. Completeness: does the answer address all aspects of the question?

Respond in JSON:
{{
    "support_level": "supported|partially_supported|unsupported",
    "valid_citations": true/false,
    "hallucination_detected": true/false,
    "hallucinated_claims": ["..."],
    "completeness": "complete|partial|incomplete",
    "issues": ["..."],
    "confidence_adjustment": -0.2 to 0.0
}}"""


CONFIDENCE_ASSESSMENT_PROMPT = """Assess the overall confidence of this compliance answer.

QUESTION: {question}
ANSWER: {answer}
EVIDENCE QUALITY: {evidence_quality}
VERIFICATION RESULT: {verification}

Rate confidence from 0.0 to 1.0 considering:
- Evidence relevance and coverage
- Answer completeness
- Verification results
- Regulatory specificity

Respond in JSON:
{{"confidence": 0.0-1.0, "reasoning": "brief explanation", "risk_level": "low|medium|high"}}"""


def format_evidence(chunks: list[dict]) -> str:
    """Format evidence chunks for prompt injection."""
    parts = []
    for i, chunk in enumerate(chunks, 1):
        section = chunk.get("section_title", "")
        page = chunk.get("page_number", "?")
        doc_id = chunk.get("document_id", "unknown")[:8]
        text = chunk.get("text", "")

        header = f"[Chunk {i}] (Doc: {doc_id}, Page: {page}"
        if section:
            header += f", Section: {section}"
        header += ")"

        parts.append(f"{header}\n{text}")
    return "\n\n---\n\n".join(parts)
