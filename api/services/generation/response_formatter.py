"""
Response formatter — assemble final query response with citations, confidence, metadata.
"""

from __future__ import annotations

from typing import Any, Dict, List


def build_citations(evidence_chunks: List[Dict[str, Any]], answer: str) -> List[Dict[str, Any]]:
    """Extract cited chunks from the answer and build citation objects."""
    import re

    cited_indices = set()
    for match in re.finditer(r"\[Chunk (\d+)\]", answer):
        cited_indices.add(int(match.group(1)))

    citations = []
    for i, chunk in enumerate(evidence_chunks, 1):
        if i in cited_indices:
            citations.append({
                "chunk_index": i,
                "document_id": chunk.get("document_id", ""),
                "page_number": chunk.get("page_number"),
                "section_title": chunk.get("section_title"),
                "text_excerpt": chunk.get("text", "")[:300],
                "relevance_score": chunk.get("score", 0.0),
            })

    return citations


def format_response(
    question: str,
    answer: str,
    evidence_chunks: List[Dict[str, Any]],
    confidence: Dict[str, Any],
    verification: Dict[str, Any],
    routing: Dict[str, Any],
    processing_time_ms: float,
) -> Dict[str, Any]:
    """Assemble the complete query response."""
    citations = build_citations(evidence_chunks, answer)

    return {
        "question": question,
        "answer": answer,
        "confidence": confidence,
        "citations": citations,
        "verification": {
            "support_level": verification.get("support_level", "unknown"),
            "hallucination_detected": verification.get("hallucination_detected", False),
            "completeness": verification.get("completeness", "unknown"),
            "issues": verification.get("issues", []),
        },
        "metadata": {
            "domain": routing.get("domain", "general_compliance"),
            "query_type": routing.get("query_type", "factual"),
            "complexity": routing.get("complexity", "moderate"),
            "search_strategy": routing.get("search_strategy", "hybrid"),
            "evidence_chunks_used": len(evidence_chunks),
            "citations_count": len(citations),
            "processing_time_ms": round(processing_time_ms, 1),
        },
    }
