"""
BM25 search — sparse keyword retrieval using rank_bm25.
In-memory index rebuilt per-query from Qdrant payloads (for simplicity)
or maintained as a persistent in-memory structure.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from loguru import logger
from qdrant_client.http.models import FieldCondition, Filter, MatchValue

from api.core.config import get_settings
from api.services.ingestion.indexer import COLLECTION_NAME, get_qdrant_client
from api.utils.text_utils import tokenize_for_bm25

settings = get_settings()

try:
    from rank_bm25 import BM25Okapi

    _HAS_BM25 = True
except ImportError:
    _HAS_BM25 = False
    logger.warning("rank_bm25 not installed — BM25 search disabled")


def bm25_search(
    query: str,
    tenant_id: str,
    top_k: int = 20,
    document_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    BM25 keyword search over chunk texts stored in Qdrant.
    Fetches all tenant chunks, builds ephemeral BM25 index, returns top-k.
    """
    if not _HAS_BM25:
        return []

    client = get_qdrant_client()

    # Scroll all chunks for tenant
    must_conditions = [
        FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id)),
    ]

    all_points = []
    offset = None
    while True:
        results, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            scroll_filter=Filter(must=must_conditions),
            limit=500,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        all_points.extend(results)
        if next_offset is None:
            break
        offset = next_offset

    if not all_points:
        return []

    # Build BM25 index
    corpus_tokens = []
    point_data = []
    for point in all_points:
        text = point.payload.get("text", "")
        tokens = tokenize_for_bm25(text)
        corpus_tokens.append(tokens)
        point_data.append({
            "vector_id": str(point.id),
            "text": text,
            "contextual_text": point.payload.get("contextual_text", ""),
            "document_id": point.payload.get("document_id"),
            "page_number": point.payload.get("page_number"),
            "section_title": point.payload.get("section_title"),
            "chunk_index": point.payload.get("chunk_index"),
        })

    bm25 = BM25Okapi(corpus_tokens)
    query_tokens = tokenize_for_bm25(query)
    scores = bm25.get_scores(query_tokens)

    # Rank and return top-k
    scored = list(zip(scores, point_data))
    scored.sort(key=lambda x: x[0], reverse=True)

    results = []
    for score, data in scored[:top_k]:
        if score <= 0:
            break
        data["score"] = float(score)
        data["search_type"] = "bm25"
        results.append(data)

    logger.debug(f"BM25 search returned {len(results)} results from {len(all_points)} chunks")
    return results
