"""
Contextual enricher — generates contextual descriptions for each chunk
using LLM-based summarization (Contextual Retrieval technique).
"""

from __future__ import annotations

from typing import Any, Dict, List

from loguru import logger

from api.core.config import get_settings
from api.utils.llm_client import get_llm_client
from api.utils.text_utils import truncate_text

settings = get_settings()

CONTEXTUAL_PROMPT_TEMPLATE = """You are a healthcare compliance document analyst. Given the following document and a specific chunk from it, provide a brief contextual description (2-3 sentences) that situates the chunk within the document. Focus on:
- What regulation, standard, or policy area the chunk relates to
- The section or topic context
- Any compliance requirements mentioned

DOCUMENT TITLE: {doc_title}

SURROUNDING CONTEXT (previous chunk summary):
{prev_context}

CHUNK TEXT:
{chunk_text}

Provide ONLY the contextual description, no preamble:"""


async def enrich_chunk_context(
    chunk_text: str,
    doc_title: str,
    prev_context: str = "",
) -> str:
    """Generate a contextual description for a single chunk."""
    try:
        llm = get_llm_client()
        prompt = CONTEXTUAL_PROMPT_TEMPLATE.format(
            doc_title=doc_title,
            prev_context=truncate_text(prev_context, 500) or "N/A",
            chunk_text=truncate_text(chunk_text, 1500),
        )
        response = await llm.generate(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=200,
        )
        return response.strip()
    except Exception as exc:
        logger.warning(f"Contextual enrichment failed, using fallback: {exc}")
        return _fallback_context(chunk_text, doc_title)


def _fallback_context(chunk_text: str, doc_title: str, section_title: str | None = None) -> str:
    summary = truncate_text(" ".join(chunk_text.split()), 220)
    context_parts = [f"Document: {doc_title}."]
    if section_title:
        context_parts.append(f"Section: {section_title}.")
    context_parts.append(f"Key content: {summary}")
    return " ".join(context_parts)


async def enrich_chunks(chunks: List[Dict[str, Any]], doc_title: str) -> List[Dict[str, Any]]:
    """Enrich all chunks with contextual descriptions."""
    max_llm_chunks = max(0, int(getattr(settings, "CONTEXTUAL_ENRICHMENT_MAX_LLM_CHUNKS", 25)))

    if len(chunks) > max_llm_chunks:
        logger.info(
            f"Skipping per-chunk LLM enrichment for '{doc_title}' because {len(chunks)} chunks exceeds {max_llm_chunks}"
        )
        for chunk in chunks:
            chunk["contextual_text"] = _fallback_context(
                chunk_text=chunk["text"],
                doc_title=doc_title,
                section_title=chunk.get("section_title"),
            )
        return chunks

    prev_context = ""
    for chunk in chunks:
        contextual_text = await enrich_chunk_context(
            chunk_text=chunk["text"],
            doc_title=doc_title,
            prev_context=prev_context,
        )
        chunk["contextual_text"] = contextual_text
        prev_context = contextual_text

    logger.info(f"Enriched {len(chunks)} chunks for '{doc_title}'")
    return chunks
