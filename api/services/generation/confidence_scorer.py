"""
Confidence scorer — compute multi-signal confidence score.
"""

from __future__ import annotations

from typing import Any, Dict, List

from loguru import logger

from api.services.generation.prompt_templates import CONFIDENCE_ASSESSMENT_PROMPT
from api.utils.llm_client import get_llm_client


def compute_heuristic_confidence(
    evidence_quality: float,
    verification: Dict[str, Any],
    num_evidence: int,
    citations_used: int,
) -> float:
    """Rule-based confidence scoring."""
    base_score = evidence_quality

    # Adjust for verification
    support = verification.get("support_level", "partially_supported")
    if support == "supported":
        base_score += 0.15
    elif support == "unsupported":
        base_score -= 0.3

    if verification.get("hallucination_detected"):
        base_score -= 0.25

    completeness = verification.get("completeness", "partial")
    if completeness == "complete":
        base_score += 0.1
    elif completeness == "incomplete":
        base_score -= 0.15

    # Citation coverage
    if num_evidence > 0:
        citation_ratio = citations_used / num_evidence
        base_score += citation_ratio * 0.1

    # Confidence adjustment from verifier
    base_score += verification.get("confidence_adjustment", 0.0)

    return max(0.0, min(1.0, round(base_score, 3)))


async def score_confidence(
    question: str,
    answer: str,
    evidence_quality: float,
    verification: Dict[str, Any],
    num_evidence: int,
    citations_used: int,
    used_fallback: bool = False,
) -> Dict[str, Any]:
    """
    Compute final confidence score using heuristic + optional LLM assessment.
    """
    heuristic = compute_heuristic_confidence(
        evidence_quality, verification, num_evidence, citations_used
    )

    if used_fallback:
        capped = 0.18 if num_evidence == 0 else min(heuristic, 0.42)
        return {
            "overall": round(capped, 3),
            "heuristic": round(capped, 3),
            "llm_assessment": None,
            "risk_level": "high",
            "evidence_quality": round(evidence_quality, 3),
        }

    # For high-stakes answers, also get LLM assessment
    llm_confidence = None
    risk_level = "medium"

    try:
        should_run_llm_assessment = (
            verification.get("hallucination_detected")
            or verification.get("support_level") == "unsupported"
            or heuristic < 0.45
        )
        if should_run_llm_assessment:
            llm = get_llm_client()
            prompt = CONFIDENCE_ASSESSMENT_PROMPT.format(
                question=question,
                answer=answer[:1000],
                evidence_quality=f"{evidence_quality:.2f}",
                verification=str(verification)[:500],
            )
            result = await llm.generate_json(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=200,
            )
            llm_confidence = result.get("confidence", heuristic)
            risk_level = result.get("risk_level", "medium")
    except Exception as exc:
        logger.warning(f"LLM confidence assessment failed: {exc}")

    # Blend scores
    if llm_confidence is not None:
        final = 0.6 * heuristic + 0.4 * llm_confidence
    else:
        final = heuristic

    if final >= 0.8:
        risk_level = "low"
    elif final >= 0.5:
        risk_level = "medium"
    else:
        risk_level = "high"

    return {
        "overall": round(final, 3),
        "heuristic": heuristic,
        "llm_assessment": llm_confidence,
        "risk_level": risk_level,
        "evidence_quality": round(evidence_quality, 3),
    }
