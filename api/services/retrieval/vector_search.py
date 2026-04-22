"""
Vector search — dense retrieval via Qdrant.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from api.services.ingestion.embedder import embed_single
from api.services.ingestion.indexer import search_vectors


def vector_search(
    query: str,
    tenant_id: str,
    top_k: int = 20,
    score_threshold: float = 0.0,
    document_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Perform dense vector search for a query."""
    query_embedding = embed_single(query)
    results = search_vectors(
        query_vector=query_embedding,
        tenant_id=tenant_id,
        limit=top_k,
        score_threshold=score_threshold,
        document_ids=document_ids,
    )
    # Tag results with source
    for r in results:
        r["search_type"] = "vector"
    return results
