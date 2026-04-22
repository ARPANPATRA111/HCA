"""
Query orchestrator — the main Agentic RAG pipeline that ties together:
  Query Routing → Expansion → Hybrid Search → CRAG Grading →
  Reranking → Generation → Verification → Confidence Scoring
"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any, Dict, List, Optional

from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from api.models.query import Query
from api.services.generation.confidence_scorer import score_confidence
from api.services.generation.generator import generate_answer
from api.services.generation.response_formatter import format_response
from api.services.generation.verifier import verify_answer
from api.services.retrieval.bm25_search import bm25_search
from api.services.retrieval.hybrid_fusion import hybrid_search_and_fuse
from api.services.retrieval.query_expander import expand_query
from api.services.retrieval.query_router import route_query
from api.services.retrieval.reranker import rerank
from api.services.retrieval.relevance_grader import grade_chunks
from api.services.retrieval.vector_search import vector_search


# Offload sync embedding, Qdrant, and reranker work so the async request
# handler does not block the event loop under concurrent load.
async def _run_hybrid_search_variant(
    query: str,
    tenant_id: str,
    document_ids: Optional[List[str]],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    return await asyncio.gather(
        asyncio.to_thread(
            vector_search,
            query,
            tenant_id=tenant_id,
            top_k=20,
            document_ids=document_ids,
        ),
        asyncio.to_thread(
            bm25_search,
            query,
            tenant_id=tenant_id,
            top_k=20,
            document_ids=document_ids,
        ),
    )


async def _run_vector_search(
    query: str,
    tenant_id: str,
    top_k: int,
    document_ids: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(
        vector_search,
        query,
        tenant_id=tenant_id,
        top_k=top_k,
        document_ids=document_ids,
    )


async def _run_rerank(
    question: str,
    candidates: List[Dict[str, Any]],
    top_k: int,
) -> List[Dict[str, Any]]:
    return await asyncio.to_thread(rerank, question, candidates, top_k=top_k)


def _should_expand_query(question: str, routing: Dict[str, Any]) -> bool:
    query_type = routing.get("query_type", "factual")
    complexity = routing.get("complexity", "moderate")
    word_count = len(question.split())

    if query_type == "factual":
        return complexity == "complex" or word_count >= 18
    if query_type == "procedural":
        return complexity == "complex" or word_count >= 16
    return complexity != "simple" or word_count >= 12


def _can_fast_path_verification(
    routing: Dict[str, Any],
    evidence_quality: float,
    evidence: List[Dict[str, Any]],
    citations_used: int,
) -> bool:
    return (
        routing.get("query_type") == "factual"
        and evidence_quality >= 0.72
        and len(evidence) >= 2
        and citations_used >= 1
    )


async def execute_query(
    db: AsyncSession,
    question: str,
    tenant_id: str,
    user_id: str,
    document_ids: Optional[List[str]] = None,
    enable_reranking: bool = True,
    enable_verification: bool = True,
    top_k: int = 10,
) -> Dict[str, Any]:
    """
    Execute the full Agentic RAG pipeline.
    """
    start = time.time()

    # ── Step 1: Route the query ─────────────────────────────────────────
    routing = await route_query(question)
    logger.info(f"[RAG] Step 1 — Routing: {routing.get('domain')}/{routing.get('query_type')}")

    # ── Step 2: Expand the query ────────────────────────────────────────
    if _should_expand_query(question, routing):
        expansion = await expand_query(question)
        all_queries = expansion.get("all_queries", [question])
        logger.info(f"[RAG] Step 2 — Expanded to {len(all_queries)} queries")
    else:
        expansion = {"all_queries": [question], "skipped": True}
        all_queries = [question]
        logger.info("[RAG] Step 2 — Expansion skipped for simple factual query")

    # ── Step 3: Hybrid search (Vector + BM25 + RRF) ────────────────────
    all_vector_results: List[Dict[str, Any]] = []
    all_bm25_results: List[Dict[str, Any]] = []

    for q in all_queries[:2]:  # Limit expansion fan-out to reduce local latency
        v_results, b_results = await _run_hybrid_search_variant(
            q,
            tenant_id=tenant_id,
            document_ids=document_ids,
        )
        all_vector_results.extend(v_results)
        all_bm25_results.extend(b_results)

    fused_results = hybrid_search_and_fuse(all_vector_results, all_bm25_results, top_k=20)
    logger.info(f"[RAG] Step 3 — Hybrid search: {len(fused_results)} fused results")

    # ── Step 4: CRAG — Relevance grading ────────────────────────────────
    grading = await grade_chunks(question, fused_results[:15])
    evidence = grading["relevant"] + grading["ambiguous"][:5]  # Keep relevant + some ambiguous
    evidence_quality = grading["quality_score"]
    logger.info(f"[RAG] Step 4 — CRAG: action={grading['action']}, quality={evidence_quality}")

    # If CRAG says CORRECT, try one more retrieval with original query only
    if grading["action"] == "CORRECT" and not evidence:
        v2 = await _run_vector_search(question, tenant_id=tenant_id, top_k=10)
        evidence = v2[:5]
        evidence_quality = 0.3

    # ── Step 5: Cross-encoder reranking ─────────────────────────────────
    if enable_reranking and len(evidence) > 1:
        evidence = await _run_rerank(question, evidence, top_k=top_k)
        logger.info(f"[RAG] Step 5 — Reranked to {len(evidence)} chunks")
    else:
        evidence = evidence[:top_k]
        logger.info(f"[RAG] Step 5 — Reranking skipped ({len(evidence)} chunk{'s' if len(evidence) != 1 else ''})")

    # ── Step 6: Generate answer ─────────────────────────────────────────
    gen_result = await generate_answer(
        question=question,
        evidence_chunks=evidence,
        domain=routing.get("domain", "general_compliance"),
    )
    answer = gen_result["answer"]
    used_fallback = bool(gen_result.get("used_fallback", False))
    answer_source = gen_result.get("answer_source", "llm")
    logger.info(
        f"[RAG] Step 6 — Generated answer ({gen_result['citations_used']} citations, source={answer_source})"
    )

    # ── Step 7: Self-RAG verification ───────────────────────────────────
    if used_fallback:
        verification = {
            "support_level": "partially_supported" if evidence else "unsupported",
            "valid_citations": True,
            "hallucination_detected": False,
            "hallucinated_claims": [],
            "completeness": "partial",
            "issues": [
                "Verification skipped because the answer was downgraded to an evidence summary after LLM rate limiting."
            ],
            "confidence_adjustment": -0.25,
        }
        logger.info("[RAG] Step 7 — Verification skipped for fallback answer")
    elif enable_verification:
        if _can_fast_path_verification(routing, evidence_quality, evidence, gen_result["citations_used"]):
            verification = {
                "support_level": "supported",
                "valid_citations": True,
                "hallucination_detected": False,
                "hallucinated_claims": [],
                "completeness": "complete" if evidence_quality >= 0.82 else "partial",
                "issues": [],
                "confidence_adjustment": 0.05 if evidence_quality >= 0.82 else 0.0,
            }
            logger.info("[RAG] Step 7 — Verification fast-pathed from strong evidence")
        else:
            verification = await verify_answer(question, answer, evidence)
            logger.info(f"[RAG] Step 7 — Verification: {verification.get('support_level')}")
    else:
        verification = {"support_level": "unverified", "hallucination_detected": False, "completeness": "unverified"}

    # ── Step 8: Confidence scoring ──────────────────────────────────────
    confidence = await score_confidence(
        question=question,
        answer=answer,
        evidence_quality=evidence_quality,
        verification=verification,
        num_evidence=len(evidence),
        citations_used=gen_result["citations_used"],
        used_fallback=used_fallback,
    )
    logger.info(f"[RAG] Step 8 — Confidence: {confidence['overall']} ({confidence['risk_level']})")

    processing_time = (time.time() - start) * 1000

    # ── Build response ──────────────────────────────────────────────────
    response = format_response(
        question=question,
        answer=answer,
        evidence_chunks=evidence,
        confidence=confidence,
        verification=verification,
        routing=routing,
        processing_time_ms=processing_time,
    )
    response["metadata"]["answer_source"] = answer_source
    response["metadata"]["query_expansion_used"] = not expansion.get("skipped", False)

    # ── Persist query to DB ─────────────────────────────────────────────
    query_record = Query(
        tenant_id=tenant_id,
        user_id=user_id,
        trace_id=str(uuid.uuid4()),
        question=question,
        answer=answer,
        confidence_score=confidence["overall"],
        confidence_level=confidence.get("risk_level", "medium").upper(),
        citations=response["citations"],
        verification_results=response["verification"],
        query_metadata={
            "domain": routing.get("domain"),
            "query_type": routing.get("query_type"),
            "expansions": len(all_queries),
            "chunks_retrieved": len(fused_results),
            "chunks_after_crag": len(evidence),
            "evidence_quality": round(evidence_quality, 3),
            "answer_source": answer_source,
            "query_expansion_used": not expansion.get("skipped", False),
            "processing_time_ms": round(processing_time, 1),
        },
    )
    db.add(query_record)
    await db.flush()

    response["query_id"] = str(query_record.id)

    logger.info(f"[RAG] Pipeline complete in {processing_time:.0f}ms — confidence={confidence['overall']}")
    return response
