"""
Text utility functions: cleaning, normalisation, BM25 tokenisation, text stats.
"""

from __future__ import annotations

import re
import unicodedata
from typing import List


def clean_text(text: str) -> str:
    """Normalise unicode, collapse whitespace, strip control chars."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def truncate_text(text: str, max_chars: int = 2000) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "…"


def count_tokens_approx(text: str) -> int:
    """Rough token estimate: ~4 chars per token for English."""
    return max(1, len(text) // 4)


# ── BM25 tokenisation ──────────────────────────────────────────────────────

_STOP_WORDS = frozenset(
    "a an the and or but if in on at to for is it of by be as do"
    " from with has had was were will this that which what where"
    " who how all each no not than too very so can any its".split()
)


def tokenize_for_bm25(text: str) -> List[str]:
    """Lowercase tokenisation with stop-word removal for BM25 index."""
    text = clean_text(text).lower()
    tokens = re.findall(r"[a-z0-9]+", text)
    return [t for t in tokens if t not in _STOP_WORDS and len(t) > 1]


def extract_sentences(text: str) -> List[str]:
    """Naive sentence splitter using punctuation heuristics."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if s.strip()]


def compute_text_stats(text: str) -> dict:
    words = text.split()
    sentences = extract_sentences(text)
    return {
        "char_count": len(text),
        "word_count": len(words),
        "sentence_count": len(sentences),
        "approx_tokens": count_tokens_approx(text),
    }
