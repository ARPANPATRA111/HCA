"""
Chunker — semantic-aware text chunking with overlap.
Supports hierarchical section detection for healthcare documents.
"""

from __future__ import annotations

import re
from typing import List, Optional

from api.core.config import get_settings

settings = get_settings()


def is_probable_heading(line: str, next_line: str | None = None) -> bool:
    """Heuristically detect headings from short numbered, uppercase, or title-cased lines."""
    normalized = re.sub(r"\s+", " ", (line or "")).strip()
    if not normalized or len(normalized) < 4 or len(normalized) > 100:
        return False

    if normalized[-1] in ".!?;":
        return False

    # Numbered sections: "1.2.3 Title" or "Section 5: Title"
    if re.match(r"^(\d+\.?)+\s+\w", normalized):
        return True
    if re.match(r"^(section|article|part|chapter)\s+\d", normalized, re.IGNORECASE):
        return True

    # ALL CAPS headings
    if normalized.isupper() and 3 < len(normalized) < 100:
        return True

    words = re.findall(r"[A-Za-z][A-Za-z/&-]*", normalized)
    if not 1 < len(words) <= 8:
        return False

    stopwords = {"a", "an", "and", "for", "in", "of", "on", "or", "the", "to", "with"}
    content_words = [word for word in words if word.lower() not in stopwords] or words
    title_like_words = sum(1 for word in content_words if word[0].isupper() or word.isupper())
    if title_like_words < max(1, len(content_words) - 1):
        return False

    next_normalized = re.sub(r"\s+", " ", (next_line or "")).strip()
    if next_normalized and next_normalized[-1:] not in ".!?;" and len(next_normalized.split()) <= 8:
        return False

    return True


def detect_section_title(text: str) -> Optional[str]:
    """Detect a representative section title from the start of a chunk."""
    lines = [line.strip() for line in text.strip().split("\n") if line.strip()]
    for index, line in enumerate(lines[:6]):
        next_line = lines[index + 1] if index + 1 < len(lines) else None
        if is_probable_heading(line, next_line):
            return line[:100]
    return None


_detect_section_title = detect_section_title


def chunk_text(
    text: str,
    chunk_size: int = 0,
    chunk_overlap: int = 0,
    page_number: int = 1,
) -> List[dict]:
    """
    Split text into overlapping chunks with metadata.
    Uses paragraph boundaries as soft breakpoints.
    """
    if chunk_size <= 0:
        chunk_size = int(getattr(settings, "CHUNK_SIZE", getattr(settings, "CHUNK_MAX_SIZE", 512)))
    if chunk_overlap <= 0:
        chunk_overlap = int(getattr(settings, "CHUNK_OVERLAP", 50))

    if not text or not text.strip():
        return []

    # Split into paragraphs first
    paragraphs = re.split(r"\n\s*\n", text)
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    chunks = []
    current_chunk: List[str] = []
    current_length = 0

    for para in paragraphs:
        para_len = len(para)

        # If a single paragraph exceeds chunk_size, split by sentences
        if para_len > chunk_size:
            if current_chunk:
                chunk_text_joined = "\n\n".join(current_chunk)
                chunks.append(chunk_text_joined)
                current_chunk = []
                current_length = 0

            # Sentence-level splitting
            sentences = re.split(r"(?<=[.!?])\s+", para)
            sent_chunk: List[str] = []
            sent_len = 0
            for sent in sentences:
                if sent_len + len(sent) > chunk_size and sent_chunk:
                    chunks.append(" ".join(sent_chunk))
                    # Keep overlap
                    overlap_text = " ".join(sent_chunk)
                    if len(overlap_text) > chunk_overlap:
                        overlap_text = overlap_text[-chunk_overlap:]
                    sent_chunk = [overlap_text, sent] if chunk_overlap > 0 else [sent]
                    sent_len = len(" ".join(sent_chunk))
                else:
                    sent_chunk.append(sent)
                    sent_len += len(sent) + 1
            if sent_chunk:
                chunks.append(" ".join(sent_chunk))
            continue

        if current_length + para_len > chunk_size and current_chunk:
            chunk_text_joined = "\n\n".join(current_chunk)
            chunks.append(chunk_text_joined)

            # Compute overlap from the end of the chunk
            if chunk_overlap > 0:
                overlap_chars = chunk_text_joined[-chunk_overlap:]
                current_chunk = [overlap_chars]
                current_length = len(overlap_chars)
            else:
                current_chunk = []
                current_length = 0

        current_chunk.append(para)
        current_length += para_len

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    # Build chunk dicts with metadata
    results = []
    for idx, chunk in enumerate(chunks):
        section_title = detect_section_title(chunk)
        results.append({
            "index": idx,
            "text": chunk,
            "char_count": len(chunk),
            "page_number": page_number,
            "section_title": section_title,
        })

    return results


def chunk_pages(pages: List[dict], chunk_size: int = 0, chunk_overlap: int = 0) -> List[dict]:
    """Chunk all pages, preserving page number metadata."""
    all_chunks = []
    for page in pages:
        page_chunks = chunk_text(
            page["text"],
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            page_number=page.get("page_number", 1),
        )
        all_chunks.extend(page_chunks)

    # Re-index globally
    for i, chunk in enumerate(all_chunks):
        chunk["index"] = i

    return all_chunks
