"""
Hybrid Fusion — Reciprocal Rank Fusion (RRF) to merge vector + BM25 results.
"""

from __future__ import annotations

from typing import Any, Dict, List

from loguru import logger

RRF_K = 60  # Standard RRF constant


def reciprocal_rank_fusion(
    result_lists: List[List[Dict[str, Any]]],
    k: int = RRF_K,
) -> List[Dict[str, Any]]:
    """
    Merge multiple ranked result lists using Reciprocal Rank Fusion.
    RRF_score(d) = Σ 1/(k + rank_i(d)) for each list i
    """
    doc_scores: Dict[str, float] = {}
    doc_data: Dict[str, Dict[str, Any]] = {}
    doc_sources: Dict[str, List[str]] = {}

    for result_list in result_lists:
        for rank, item in enumerate(result_list, start=1):
            doc_id = item.get("vector_id", "")
            if not doc_id:
                continue

            rrf_score = 1.0 / (k + rank)
            doc_scores[doc_id] = doc_scores.get(doc_id, 0.0) + rrf_score

            if doc_id not in doc_data:
                doc_data[doc_id] = item.copy()
                doc_sources[doc_id] = []

            search_type = item.get("search_type", "unknown")
            if search_type not in doc_sources[doc_id]:
                doc_sources[doc_id].append(search_type)

    # Sort by fused score
    ranked = sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)

    results = []
    for doc_id, fused_score in ranked:
        entry = doc_data[doc_id].copy()
        entry["rrf_score"] = round(fused_score, 6)
        entry["original_score"] = entry.get("score", 0.0)
        entry["score"] = round(fused_score, 6)
        entry["retrieval_sources"] = doc_sources.get(doc_id, [])
        results.append(entry)

    logger.debug(f"RRF fused {sum(len(r) for r in result_lists)} results → {len(results)} unique")
    return results


def hybrid_search_and_fuse(
    vector_results: List[Dict[str, Any]],
    bm25_results: List[Dict[str, Any]],
    top_k: int = 20,
) -> List[Dict[str, Any]]:
    """Convenience: fuse vector + BM25 results and return top-k."""
    fused = reciprocal_rank_fusion([vector_results, bm25_results])
    return fused[:top_k]
