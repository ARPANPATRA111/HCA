"""
Indexer — store embeddings in Qdrant vector database.
Supports upsert, search, delete, and collection management.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from uuid import uuid4

import httpx
from loguru import logger
from qdrant_client import QdrantClient
from qdrant_client.http.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    VectorParams,
)

from api.core.config import get_settings

settings = get_settings()

_client: Optional[QdrantClient] = None


def get_qdrant_client() -> QdrantClient:
    global _client
    if _client is None:
        qdrant_url = getattr(settings, "QDRANT_URL", None)
        if qdrant_url:
            _client = QdrantClient(url=qdrant_url)
        else:
            # Backward compatibility for older config keys.
            _client = QdrantClient(
                host=getattr(settings, "QDRANT_HOST", "qdrant"),
                port=int(getattr(settings, "QDRANT_PORT", 6333)),
            )
    return _client


COLLECTION_NAME = getattr(settings, "QDRANT_COLLECTION", "ehca_chunks")


def _get_qdrant_rest_url() -> str:
    qdrant_url = getattr(settings, "QDRANT_URL", None)
    if qdrant_url:
        return qdrant_url.rstrip("/")

    host = getattr(settings, "QDRANT_HOST", "qdrant")
    port = int(getattr(settings, "QDRANT_PORT", 6333))
    return f"http://{host}:{port}"


async def ensure_collection(dimension: int = 384) -> None:
    """Create the Qdrant collection if it doesn't exist."""
    client = get_qdrant_client()
    collections = client.get_collections().collections
    existing = [c.name for c in collections]

    if COLLECTION_NAME not in existing:
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
        )
        logger.info(f"Created Qdrant collection '{COLLECTION_NAME}' (dim={dimension})")
    else:
        logger.debug(f"Qdrant collection '{COLLECTION_NAME}' already exists")


def index_chunks(
    chunks: List[Dict[str, Any]],
    embeddings: List[List[float]],
    document_id: str,
    tenant_id: str,
) -> List[str]:
    """
    Upsert chunk embeddings into Qdrant.
    Returns list of generated vector IDs.
    """
    client = get_qdrant_client()
    points = []
    vector_ids = []

    for chunk, embedding in zip(chunks, embeddings):
        vector_id = str(uuid4())
        vector_ids.append(vector_id)

        points.append(
            PointStruct(
                id=vector_id,
                vector=embedding,
                payload={
                    "document_id": document_id,
                    "tenant_id": tenant_id,
                    "chunk_index": chunk["index"],
                    "page_number": chunk.get("page_number", 1),
                    "section_title": chunk.get("section_title"),
                    "text": chunk["text"],
                    "contextual_text": chunk.get("contextual_text", ""),
                    "char_count": chunk.get("char_count", len(chunk["text"])),
                },
            )
        )

    # Batch upsert (Qdrant handles batching internally for reasonable sizes)
    BATCH_SIZE = 100
    for i in range(0, len(points), BATCH_SIZE):
        batch = points[i : i + BATCH_SIZE]
        client.upsert(collection_name=COLLECTION_NAME, points=batch)

    logger.info(f"Indexed {len(points)} chunks for document {document_id}")
    return vector_ids


def delete_document_vectors(document_id: str, tenant_id: str) -> int:
    """Delete all vectors for a specific document."""
    client = get_qdrant_client()
    client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=Filter(
            must=[
                FieldCondition(key="document_id", match=MatchValue(value=document_id)),
                FieldCondition(key="tenant_id", match=MatchValue(value=tenant_id)),
            ]
        ),
    )
    logger.info(f"Deleted vectors for document {document_id}")
    return 0


def search_vectors(
    query_vector: List[float],
    tenant_id: str,
    limit: int = 20,
    score_threshold: float = 0.0,
    document_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """Search for similar vectors scoped to a tenant.

    Use the REST search endpoint directly for compatibility with the pinned Qdrant
    server version in docker-compose. The installed Python client is newer than the
    server and its higher-level query API targets a newer endpoint that 1.8.x lacks.
    """
    filter_payload: Dict[str, Any] = {
        "must": [
            {"key": "tenant_id", "match": {"value": tenant_id}},
        ]
    }
    if document_ids:
        if len(document_ids) == 1:
            filter_payload["must"].append(
                {"key": "document_id", "match": {"value": document_ids[0]}}
            )
        else:
            filter_payload["should"] = [
                {"key": "document_id", "match": {"value": document_id}}
                for document_id in document_ids
            ]

    request_payload: Dict[str, Any] = {
        "vector": query_vector,
        "limit": limit,
        "filter": filter_payload,
        "with_payload": True,
        "with_vector": False,
    }
    if score_threshold > 0:
        request_payload["score_threshold"] = score_threshold

    response = httpx.post(
        f"{_get_qdrant_rest_url()}/collections/{COLLECTION_NAME}/points/search",
        json=request_payload,
        timeout=30.0,
    )
    response.raise_for_status()
    results = response.json().get("result", [])

    return [
        {
            "vector_id": str(hit.get("id")),
            "score": hit.get("score", 0.0),
            "text": hit.get("payload", {}).get("text", ""),
            "contextual_text": hit.get("payload", {}).get("contextual_text", ""),
            "document_id": hit.get("payload", {}).get("document_id"),
            "page_number": hit.get("payload", {}).get("page_number"),
            "section_title": hit.get("payload", {}).get("section_title"),
            "chunk_index": hit.get("payload", {}).get("chunk_index"),
        }
        for hit in results
    ]


def get_collection_info() -> Dict[str, Any]:
    """Get collection statistics."""
    client = get_qdrant_client()
    try:
        info = client.get_collection(COLLECTION_NAME)
        return {
            "name": COLLECTION_NAME,
            "vectors_count": info.vectors_count,
            "points_count": info.points_count,
            "status": info.status.value if info.status else "unknown",
        }
    except Exception:
        return {"name": COLLECTION_NAME, "status": "not_found"}
