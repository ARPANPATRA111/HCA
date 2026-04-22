"""
Query Expander — generates multiple reformulations and sub-questions
for improved recall in healthcare compliance retrieval.
"""

from __future__ import annotations

from typing import Any, Dict, List

from loguru import logger

from api.utils.llm_client import get_llm_client

EXPANSION_SYSTEM_PROMPT = """You are a healthcare compliance search query expander. Given a user query, generate:
1. The original query (cleaned)
2. A regulatory-focused reformulation
3. A plain-language reformulation
4. Up to 2 sub-questions that decompose complex queries

Respond in JSON:
{"original": "...", "reformulations": ["...", "..."], "sub_questions": ["...", "..."]}"""


async def expand_query(question: str) -> Dict[str, Any]:
    """Expand a query into multiple search queries for better recall."""
    try:
        llm = get_llm_client()
        result = await llm.generate_json(
            messages=[
                {"role": "system", "content": EXPANSION_SYSTEM_PROMPT},
                {"role": "user", "content": question},
            ],
            temperature=0.1,
            max_tokens=400,
        )
        all_queries = [result.get("original", question)]
        all_queries.extend(result.get("reformulations", []))
        all_queries.extend(result.get("sub_questions", []))
        # Deduplicate while preserving order
        seen = set()
        unique = []
        for q in all_queries:
            q_lower = q.strip().lower()
            if q_lower and q_lower not in seen:
                seen.add(q_lower)
                unique.append(q.strip())

        result["all_queries"] = unique
        logger.info(f"Expanded query into {len(unique)} variants")
        return result
    except Exception as exc:
        logger.warning(f"Query expansion failed: {exc}")
        return {
            "original": question,
            "reformulations": [],
            "sub_questions": [],
            "all_queries": [question],
        }
