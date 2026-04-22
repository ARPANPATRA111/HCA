"""
Cross-encoder reranker — rerank candidate chunks using a cross-encoder model
for precise relevance scoring (more accurate than bi-encoder similarity).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from loguru import logger

from api.core.config import get_settings

settings = get_settings()

_reranker = None


def _get_reranker():
    global _reranker
    if _reranker is None:
        from sentence_transformers import CrossEncoder

        model_name = settings.RERANKER_MODEL
        logger.info(f"Loading cross-encoder reranker: {model_name}")
        _reranker = CrossEncoder(model_name)
        logger.info("Cross-encoder reranker loaded")
    return _reranker


def rerank(
    query: str,
    candidates: List[Dict[str, Any]],
    top_k: int = 10,
    score_threshold: float = 0.0,
) -> List[Dict[str, Any]]:
    """
    Rerank candidates using cross-encoder. Returns reranked list with updated scores.
    """
    if not candidates:
        return []

    reranker = _get_reranker()

    # Prepare pairs for cross-encoder
    pairs = [(query, c.get("text", "")) for c in candidates]

    # Score all pairs
    scores = reranker.predict(pairs)

    # Attach cross-encoder scores
    scored = []
    for candidate, ce_score in zip(candidates, scores):
        entry = candidate.copy()
        entry["cross_encoder_score"] = float(ce_score)
        entry["pre_rerank_score"] = entry.get("score", 0.0)
        entry["score"] = float(ce_score)
        scored.append(entry)

    # Sort by cross-encoder score descending
    scored.sort(key=lambda x: x["score"], reverse=True)

    # Apply threshold and top_k
    results = [s for s in scored if s["score"] >= score_threshold][:top_k]

    logger.debug(f"Reranked {len(candidates)} → {len(results)} candidates (threshold={score_threshold})")
    return results
