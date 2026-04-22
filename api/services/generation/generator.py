"""
Generator — LLM-based answer generation from evidence chunks.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from loguru import logger

from api.services.generation.prompt_templates import (
    COMPLIANCE_SYSTEM_PROMPT,
    GENERATION_PROMPT_TEMPLATE,
    format_evidence,
)
from api.utils.llm_client import get_llm_client


def _extract_key_sentences(text: str, max_sentences: int = 2) -> str:
    sentences = [segment.strip() for segment in re.split(r"(?<=[.!?])\s+", " ".join((text or "").split())) if segment.strip()]
    if not sentences:
        return "No specific supporting detail is available in the retrieved chunk."
    return " ".join(sentences[:max_sentences])[:420]


def _build_fallback_answer(question: str, evidence_chunks: List[Dict[str, Any]]) -> str:
    top_chunks = evidence_chunks[:3]
    lines = [
        "A full synthesized LLM answer is temporarily unavailable, so this response summarizes the retrieved evidence directly.",
        "",
        "Based on the currently retrieved documents, the available evidence supports the following:",
    ]

    for index, chunk in enumerate(top_chunks, 1):
        section = chunk.get("section_title") or "Relevant evidence"
        summary = _extract_key_sentences(chunk.get("text", ""))
        lines.append(f"{index}. {summary} [Chunk {index}]")

    lines.extend(
        [
            "",
            "Evidence notes:",
        ]
    )

    for index, chunk in enumerate(top_chunks, 1):
        excerpt = " ".join(chunk.get("text", "").split())[:240]
        section = chunk.get("section_title") or "Relevant evidence"
        lines.append(f"- [Chunk {index}] {section}: {excerpt}")

    lines.extend(
        [
            "",
            f"Question addressed: {question}",
            "Coverage note: this fallback answer only states what is supported by the retrieved documents and does not infer missing regulatory detail.",
        ]
    )
    return "\n".join(lines)


def _normalize_answer_shape(question: str, answer: str) -> str:
    """Collapse legacy multi-section answers unless the question explicitly asks for them."""
    if not answer or "direct answer to the question" not in answer.lower():
        return answer.strip()

    question_lower = question.lower()
    keep_extended_sections = any(
        token in question_lower
        for token in (
            "risk",
            "risks",
            "recommend",
            "recommended",
            "action",
            "actions",
            "implication",
            "implications",
            "reference",
            "references",
            "regulation",
            "regulatory",
            "citation",
            "citations",
        )
    )
    if keep_extended_sections:
        return answer.strip()

    sections: dict[str, list[str]] = {"direct": [], "references": [], "risks": [], "actions": []}
    current_section: str | None = None
    section_markers = {
        "direct": re.compile(r"^\s*(?:\*\*)?1[\.)]?\s*direct answer to the question:?\s*(?:\*\*)?\s*$", re.IGNORECASE),
        "references": re.compile(r"^\s*(?:\*\*)?2[\.)]?\s*relevant regulatory references:?\s*(?:\*\*)?\s*$", re.IGNORECASE),
        "risks": re.compile(r"^\s*(?:\*\*)?3[\.)]?\s*compliance implications or risks:?\s*(?:\*\*)?\s*$", re.IGNORECASE),
        "actions": re.compile(r"^\s*(?:\*\*)?4[\.)]?\s*recommended actions(?: if applicable)?:?\s*(?:\*\*)?\s*$", re.IGNORECASE),
    }

    for raw_line in answer.splitlines():
        line = raw_line.strip()
        if not line:
            if current_section and sections[current_section] and sections[current_section][-1] != "":
                sections[current_section].append("")
            continue

        matched_section = None
        for section_name, pattern in section_markers.items():
            if pattern.match(line):
                matched_section = section_name
                break

        if matched_section:
            current_section = matched_section
            continue

        if current_section:
            sections[current_section].append(line)

    direct_answer = "\n".join(sections["direct"]).strip()
    if not direct_answer:
        return answer.strip()

    evidence_note = "\n".join(sections["references"]).strip()
    if evidence_note and re.search(r"\[Chunk\s+\d+\]", evidence_note):
        return f"{direct_answer}\n\nEvidence note: {evidence_note}".strip()

    return direct_answer


async def generate_answer(
    question: str,
    evidence_chunks: List[Dict[str, Any]],
    domain: str = "general_compliance",
) -> Dict[str, Any]:
    """
    Generate a compliance answer from evidence chunks using LLM.

    Returns:
        {"answer": str, "citations_used": int, "tokens_used": int}
    """
    if not evidence_chunks:
        return {
            "answer": "I could not find sufficient evidence in the uploaded documents to answer this question. "
            "Please upload relevant compliance documents or refine your query.",
            "citations_used": 0,
            "tokens_used": 0,
        }

    evidence_text = format_evidence(evidence_chunks)
    user_prompt = GENERATION_PROMPT_TEMPLATE.format(
        evidence=evidence_text,
        question=question,
    )

    try:
        llm = get_llm_client()
        answer = await llm.generate(
            messages=[
                {"role": "system", "content": COMPLIANCE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.0,
            max_tokens=1024,
        )
    except Exception as exc:
        logger.warning(f"LLM answer generation failed, using evidence fallback: {exc}")
        fallback = _build_fallback_answer(question, evidence_chunks)
        return {
            "answer": fallback,
            "citations_used": min(len(evidence_chunks), 3),
            "tokens_used": len(fallback) // 4,
            "used_fallback": True,
            "answer_source": "fallback",
        }

    citations = re.findall(r"\[Chunk (\d+)\]", answer)
    unique_citations = len(set(citations))
    answer = _normalize_answer_shape(question, answer)

    logger.info(f"Generated answer with {unique_citations} citations from {len(evidence_chunks)} chunks")

    return {
        "answer": answer.strip(),
        "citations_used": unique_citations,
        "tokens_used": len(answer) // 4,  # approximate
        "used_fallback": False,
        "answer_source": "llm",
    }
