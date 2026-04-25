"""Regression tests for the async query orchestrator."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

from api.services.query_orchestrator import execute_query


async def test_execute_query_offloads_blocking_retrieval_and_rerank() -> None:
    fake_db = AsyncMock()
    fake_db.add = MagicMock()
    fake_db.flush = AsyncMock()

    to_thread_calls: list[str] = []

    async def fake_to_thread(func, /, *args, **kwargs):
        to_thread_calls.append(
            getattr(func, "__name__", None) or getattr(func, "_mock_name", None) or repr(func)
        )
        return func(*args, **kwargs)

    class FakeQuery:
        def __init__(self, **kwargs):
            self.id = "query-123"
            for key, value in kwargs.items():
                setattr(self, key, value)

    routing_result = {
        "domain": "hipaa",
        "query_type": "factual",
        "complexity": "moderate",
        "search_strategy": "hybrid",
    }
    verification_result = {
        "support_level": "supported",
        "hallucination_detected": False,
        "completeness": "complete",
        "issues": [],
    }
    confidence_result = {"overall": 0.91, "risk_level": "low"}

    vector_results = [
        {
            "vector_id": "vec-1",
            "text": "HIPAA evidence text",
            "document_id": "doc-1",
            "page_number": 2,
            "section_title": "Encryption",
            "chunk_index": 0,
            "score": 0.88,
            "search_type": "vector",
        }
    ]
    bm25_results = [
        {
            "vector_id": "vec-1",
            "text": "HIPAA evidence text",
            "document_id": "doc-1",
            "page_number": 2,
            "section_title": "Encryption",
            "chunk_index": 0,
            "score": 1.12,
            "search_type": "bm25",
        }
    ]
    reranked_results = [
        {
            "vector_id": "vec-1",
            "text": "HIPAA evidence text",
            "document_id": "doc-1",
            "page_number": 2,
            "section_title": "Encryption",
            "chunk_index": 0,
            "score": 0.97,
        }
    ]

    with patch("api.services.query_orchestrator.asyncio.to_thread", side_effect=fake_to_thread), \
        patch("api.services.query_orchestrator.Query", FakeQuery), \
        patch("api.services.query_orchestrator.route_query", AsyncMock(return_value=routing_result)), \
        patch("api.services.query_orchestrator.expand_query", AsyncMock(return_value={"all_queries": ["How should ePHI be encrypted?"]})), \
        patch("api.services.query_orchestrator.vector_search", return_value=vector_results), \
        patch("api.services.query_orchestrator.bm25_search", return_value=bm25_results), \
        patch("api.services.query_orchestrator.grade_chunks", AsyncMock(return_value={
            "relevant": vector_results,
            "ambiguous": [],
            "action": "PROCEED",
            "quality_score": 0.84,
        })), \
        patch("api.services.query_orchestrator.rerank", return_value=reranked_results), \
        patch("api.services.query_orchestrator.generate_answer", AsyncMock(return_value={
            "answer": "Use encryption controls as documented in [Chunk 1].",
            "citations_used": 1,
        })), \
        patch("api.services.query_orchestrator.verify_answer", AsyncMock(return_value=verification_result)), \
        patch("api.services.query_orchestrator.score_confidence", AsyncMock(return_value=confidence_result)):
        response = await execute_query(
            db=fake_db,
            question="How should ePHI be encrypted?",
            tenant_id="tenant-1",
            user_id="user-1",
            top_k=5,
        )

    assert to_thread_calls.count("vector_search") == 1
    assert to_thread_calls.count("bm25_search") == 1
    assert to_thread_calls.count("rerank") == 1
    assert response["query_id"] == "query-123"
    fake_db.add.assert_called_once()
    fake_db.flush.assert_awaited_once()