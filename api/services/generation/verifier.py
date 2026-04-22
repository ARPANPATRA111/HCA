"""
Self-RAG Verifier — verify generated answer against evidence for hallucination detection.
"""

from __future__ import annotations

from typing import Any, Dict, List

from loguru import logger

from api.services.generation.prompt_templates import VERIFICATION_PROMPT, format_evidence
from api.utils.llm_client import get_llm_client


async def verify_answer(
    question: str,
    answer: str,
    evidence_chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Self-RAG verification: check answer against evidence for hallucinations.

    Returns verification result with support level, hallucination check, completeness.
    """
    if not evidence_chunks:
        return {
            "support_level": "unsupported",
            "valid_citations": False,
            "hallucination_detected": False,
            "hallucinated_claims": [],
            "completeness": "incomplete",
            "issues": ["No evidence chunks provided"],
            "confidence_adjustment": -0.2,
        }

    evidence_text = format_evidence(evidence_chunks)
    prompt = VERIFICATION_PROMPT.format(
        question=question,
        evidence=evidence_text,
        answer=answer,
    )

    try:
        llm = get_llm_client()
        result = await llm.generate_json(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=500,
        )

        # Validate and normalize the response
        result.setdefault("support_level", "partially_supported")
        result.setdefault("valid_citations", True)
        result.setdefault("hallucination_detected", False)
        result.setdefault("hallucinated_claims", [])
        result.setdefault("completeness", "partial")
        result.setdefault("issues", [])
        result.setdefault("confidence_adjustment", 0.0)

        logger.info(
            f"Verification: support={result['support_level']}, "
            f"hallucination={result['hallucination_detected']}, "
            f"completeness={result['completeness']}"
        )
        return result

    except Exception as exc:
        logger.warning(f"Verification failed: {exc}")
        return {
            "support_level": "partially_supported",
            "valid_citations": True,
            "hallucination_detected": False,
            "hallucinated_claims": [],
            "completeness": "partial",
            "issues": [f"Verification error: {str(exc)}"],
            "confidence_adjustment": -0.05,
        }
