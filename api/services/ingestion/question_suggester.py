"""Deterministic question suggestions derived from processed document content."""

from __future__ import annotations

import os
import re
from typing import Iterable, List

from api.services.ingestion.chunker import detect_section_title, is_probable_heading

SECONDARY_HEADING_PROMPTS = {
    "document purpose": "What is the main purpose of {document}?",
    "purpose": "What is the main purpose of {document}?",
    "key statement": "What is the key compliance statement in {document}?",
    "summary": "What is the main summary of {document}?",
}


TOPIC_PATTERNS = [
    (r"\bsafeguards?\b.*\bephi\b|\bephi\b.*\bsafeguards?\b", "ePHI safeguards"),
    (r"\bsafeguards?\b", "safeguards"),
    (r"\badministrative safeguards?\b", "administrative safeguards"),
    (r"\bphysical safeguards?\b", "physical safeguards"),
    (r"\btechnical safeguards?\b", "technical safeguards"),
    (r"\baccess control\b|\buser access\b|\baccess rights\b", "access control"),
    (r"\bencryption\b", "encryption"),
    (r"\baudit trails?\b|\baudit logging\b|\blogin events\b", "audit logging"),
    (r"\bincident handling\b", "incident handling"),
    (r"\bsecurity incident procedures?\b|\bsecurity incident\b", "security incident procedures"),
    (r"\bbreach notification\b", "breach notification"),
    (r"\bconsent requirements?\b|\bexplicit consent\b|\bwithdraw consent\b", "consent requirements"),
    (r"\blawful processing\b|\blawful basis\b", "lawful processing"),
    (r"\bdata minimization\b|\bpseudonymi[sz]ed\b", "data minimization"),
    (r"\bretention\b|\bretained\b|\bretention and review\b", "retention and review"),
    (r"\bdata subject rights\b", "data subject rights"),
    (r"\bvalidation requirements?\b|\bvalidated\b", "validation requirements"),
    (r"\baudit trail controls?\b", "audit trail controls"),
    (r"\belectronic records?\b|\belectronic signatures?\b", "electronic records and signatures"),
]


def _document_label(filename: str) -> str:
    stem = os.path.splitext(os.path.basename(filename or "document"))[0]
    label = re.sub(r"[_\-]+", " ", stem)
    label = re.sub(r"\s+", " ", label).strip()
    return label or "this document"


def _clean_section_title(value: str) -> str:
    cleaned = re.sub(r"\s+", " ", (value or "")).strip(" .:-")
    return cleaned[:80]


def _extract_heading_candidates(text: str) -> List[str]:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    headings: List[str] = []

    for index, line in enumerate(lines):
        next_line = lines[index + 1] if index + 1 < len(lines) else None
        if is_probable_heading(line, next_line):
            headings.append(_clean_section_title(line))

    return headings


def _extract_topic_candidates(chunk: dict, label: str) -> tuple[List[str], List[str]]:
    primary_topics: List[str] = []
    secondary_topics: List[str] = []
    seen_primary: set[str] = set()
    seen_secondary: set[str] = set()

    def add_primary(topic: str) -> None:
        cleaned = _clean_section_title(topic)
        normalized = cleaned.lower()
        if not normalized or normalized == label.lower() or normalized in seen_primary:
            return
        seen_primary.add(normalized)
        primary_topics.append(cleaned)

    def add_secondary(topic: str) -> None:
        cleaned = _clean_section_title(topic)
        normalized = cleaned.lower()
        if not normalized or normalized in seen_secondary:
            return
        seen_secondary.add(normalized)
        secondary_topics.append(cleaned)

    text = chunk.get("text", "")
    section_title = _clean_section_title(chunk.get("section_title") or detect_section_title(text) or "")
    heading_candidates = []
    if section_title:
        heading_candidates.append(section_title)
    heading_candidates.extend(_extract_heading_candidates(text))

    for heading in heading_candidates:
        lowered = heading.lower()
        if lowered in SECONDARY_HEADING_PROMPTS:
            add_secondary(lowered)
        else:
            add_primary(heading)

    lowered_text = text.lower()
    for pattern, topic in TOPIC_PATTERNS:
        if re.search(pattern, lowered_text, re.IGNORECASE):
            add_primary(topic)

    return primary_topics, secondary_topics


def suggest_questions(
    filename: str,
    compliance_category: str,
    chunks: Iterable[dict],
    limit: int = 4,
) -> List[str]:
    """Build a short list of useful questions without requiring another LLM call."""
    label = _document_label(filename)
    _ = compliance_category

    suggestions: List[str] = []
    seen: set[str] = set()
    deferred: List[str] = []

    def add(question: str) -> None:
        normalized = re.sub(r"\s+", " ", question).strip()
        if not normalized or normalized in seen:
            return
        seen.add(normalized)
        suggestions.append(normalized)

    for chunk in chunks:
        primary_topics, secondary_topics = _extract_topic_candidates(chunk, label)

        for topic in primary_topics:
            add(f"What does {label} say about {topic}?")
            if len(suggestions) >= limit:
                return suggestions[:limit]

        for topic in secondary_topics:
            question = SECONDARY_HEADING_PROMPTS[topic].format(document=label)
            normalized = re.sub(r"\s+", " ", question).strip()
            if normalized not in seen and normalized not in deferred:
                deferred.append(normalized)

        if len(suggestions) >= limit:
            break

    for question in deferred:
        add(question)
        if len(suggestions) >= limit:
            break

    return suggestions[:limit]