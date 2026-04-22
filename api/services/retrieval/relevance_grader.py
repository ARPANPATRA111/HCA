"""
Relevance grader — Corrective RAG (CRAG) implementation.
Grades each retrieved chunk as RELEVANT, AMBIGUOUS, or IRRELEVANT.
Triggers corrective actions when evidence quality is low.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from loguru import logger


def _tokenize(value: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", (value or "").lower()))


def _score_chunk(query: str, chunk: Dict[str, Any]) -> tuple[float, str]:
    query_tokens = _tokenize(query)
    text = chunk.get("text", "")
    contextual_text = chunk.get("contextual_text", "")
    section_title = chunk.get("section_title", "")
    combined_tokens = _tokenize(f"{section_title} {contextual_text} {text}")

    if not query_tokens or not combined_tokens:
        return 0.0, "empty_text"

    overlap_tokens = query_tokens & combined_tokens
    overlap_ratio = len(overlap_tokens) / max(len(query_tokens), 1)

    query_phrases = [
        phrase.strip()
        for phrase in re.split(r"[^a-zA-Z0-9]+", query.lower())
        if len(phrase.strip()) >= 4
    ]
    phrase_hits = sum(1 for phrase in query_phrases if phrase and phrase in text.lower())
    phrase_ratio = phrase_hits / max(len(query_phrases), 1)

    search_score = float(chunk.get("score", 0.0) or 0.0)
    normalized_search_score = max(0.0, min(search_score, 1.0))
    if search_score > 1.0:
        normalized_search_score = min(search_score / 5.0, 1.0)

    section_boost = 0.15 if section_title and overlap_tokens & _tokenize(section_title) else 0.0
    total_score = min(
        1.0,
        (overlap_ratio * 0.55) + (phrase_ratio * 0.2) + (normalized_search_score * 0.1) + section_boost,
    )

    reason = (
        f"token_overlap={len(overlap_tokens)} phrase_hits={phrase_hits} "
        f"search_score={search_score:.3f}"
    )
    return total_score, reason


async def grade_chunk(query: str, chunk_text: str) -> Dict[str, Any]:
    """Grade a single chunk for relevance to the query."""
    chunk = {"text": chunk_text}
    total_score, reason = _score_chunk(query, chunk)

    if total_score >= 0.38:
        grade = "RELEVANT"
    elif total_score >= 0.18:
        grade = "AMBIGUOUS"
    else:
        grade = "IRRELEVANT"

    return {"grade": grade, "reason": reason, "confidence": round(total_score, 3)}


async def grade_chunks(
    query: str,
    chunks: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Grade all chunks and return categorized results + corrective action.

    Returns:
        {
            "relevant": [...],
            "ambiguous": [...],
            "irrelevant": [...],
            "action": "CORRECT|REFINE|PROCEED",
            "quality_score": float
        }
    """
    relevant = []
    ambiguous = []
    irrelevant = []

    for chunk in chunks:
        heuristic_score, heuristic_reason = _score_chunk(query, chunk)
        if heuristic_score >= 0.38:
            grade_result = {"grade": "RELEVANT", "reason": heuristic_reason, "confidence": round(heuristic_score, 3)}
        elif heuristic_score >= 0.18:
            grade_result = {"grade": "AMBIGUOUS", "reason": heuristic_reason, "confidence": round(heuristic_score, 3)}
        else:
            grade_result = {"grade": "IRRELEVANT", "reason": heuristic_reason, "confidence": round(heuristic_score, 3)}

        chunk_with_grade = chunk.copy()
        chunk_with_grade["relevance_grade"] = grade_result.get("grade", "AMBIGUOUS")
        chunk_with_grade["relevance_reason"] = grade_result.get("reason", "")
        chunk_with_grade["relevance_confidence"] = grade_result.get("confidence", 0.5)

        grade = grade_result.get("grade", "AMBIGUOUS").upper()
        if grade == "RELEVANT":
            relevant.append(chunk_with_grade)
        elif grade == "AMBIGUOUS":
            ambiguous.append(chunk_with_grade)
        else:
            irrelevant.append(chunk_with_grade)

    total = len(chunks)
    quality_score = (len(relevant) + 0.5 * len(ambiguous)) / max(total, 1)

    # Determine corrective action (CRAG logic)
    if quality_score >= 0.6:
        action = "PROCEED"  # Enough evidence
    elif quality_score >= 0.3:
        action = "REFINE"  # Try query refinement
    else:
        action = "CORRECT"  # Major re-retrieval needed

    logger.info(
        f"CRAG grading: {len(relevant)} relevant, {len(ambiguous)} ambiguous, "
        f"{len(irrelevant)} irrelevant — action={action} quality={quality_score:.2f}"
    )

    return {
        "relevant": relevant,
        "ambiguous": ambiguous,
        "irrelevant": irrelevant,
        "action": action,
        "quality_score": round(quality_score, 3),
    }
