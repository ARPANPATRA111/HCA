"""
Query Router — classifies query intent and selects retrieval strategy.
Healthcare compliance domain: HIPAA, SOC2, FDA, GDPR, general.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from loguru import logger

ROUTE_SYSTEM_PROMPT = """You are a healthcare compliance query router. Classify the user query into:
- "hipaa": HIPAA Privacy/Security Rule questions
- "soc2": SOC 2 compliance, controls, trust criteria
- "fda": FDA regulations (21 CFR Part 11, device, pharma)
- "gdpr": GDPR data protection
- "general_compliance": general healthcare compliance
- "factual": simple factual lookup (no RAG needed)
- "analytical": needs cross-document analysis
- "procedural": step-by-step procedure question

Also assess complexity: "simple" (single-doc lookup) | "moderate" (multi-source) | "complex" (cross-domain analysis).

Respond in JSON only:
{"domain": "...", "query_type": "...", "complexity": "...", "search_strategy": "hybrid|vector|keyword", "requires_web_search": false}"""


DOMAIN_KEYWORDS = {
    "hipaa": {"hipaa", "ephi", "phi", "protected health information", "business associate", "covered entity"},
    "soc2": {"soc 2", "soc2", "trust service", "trust services", "processing integrity", "availability", "confidentiality"},
    "gdpr": {"gdpr", "data subject", "controller", "processor", "erasure", "consent", "article 9"},
    "fda": {"fda", "21 cfr", "part 11", "gxp", "electronic signature", "electronic record", "validation"},
}

ANALYTICAL_MARKERS = {
    "compare",
    "difference",
    "differences",
    "across",
    "assess",
    "analysis",
    "analyze",
    "gap",
    "impact",
    "versus",
}

PROCEDURAL_MARKERS = {
    "how do",
    "how should",
    "process",
    "procedure",
    "steps",
    "workflow",
    "implement",
}


def _normalize_question(question: str) -> str:
    return re.sub(r"\s+", " ", (question or "").strip().lower())


def _detect_domain(question: str) -> str:
    scores: dict[str, int] = {domain: 0 for domain in DOMAIN_KEYWORDS}
    for domain, keywords in DOMAIN_KEYWORDS.items():
        for keyword in keywords:
            if keyword in question:
                scores[domain] += 1

    best_domain = max(scores, key=scores.get)
    return best_domain if scores[best_domain] > 0 else "general_compliance"


def _detect_query_type(question: str) -> str:
    if any(marker in question for marker in ANALYTICAL_MARKERS):
        return "analytical"
    if any(marker in question for marker in PROCEDURAL_MARKERS) or question.startswith("how "):
        return "procedural"
    return "factual"


def _detect_complexity(question: str, query_type: str) -> str:
    question_length = len(question.split())
    if query_type == "analytical" or question_length > 28:
        return "complex"
    if query_type == "factual" and question_length <= 18:
        return "simple"
    return "moderate"


async def route_query(question: str) -> Dict[str, Any]:
    """Classify and route a compliance query with deterministic heuristics."""
    normalized_question = _normalize_question(question)
    domain = _detect_domain(normalized_question)
    query_type = _detect_query_type(normalized_question)
    complexity = _detect_complexity(normalized_question, query_type)

    result = {
        "domain": domain,
        "query_type": query_type,
        "complexity": complexity,
        "search_strategy": "hybrid",
        "requires_web_search": False,
    }
    logger.info(f"Query routed heuristically: domain={domain}, type={query_type}, complexity={complexity}")
    return result
