"""
Embedder — generate vector embeddings using sentence-transformers.
Supports batched encoding with configurable model.
"""

from __future__ import annotations

from typing import List, Optional

import numpy as np
from loguru import logger

from api.core.config import get_settings

settings = get_settings()

_model = None


def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        logger.info(f"Loading embedding model: {settings.EMBEDDING_MODEL}")
        _model = SentenceTransformer(settings.EMBEDDING_MODEL)
        logger.info(f"Embedding model loaded — dimension: {_model.get_sentence_embedding_dimension()}")
    return _model


def get_embedding_dimension() -> int:
    return _get_model().get_sentence_embedding_dimension()


def embed_texts(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    """Encode a list of texts into dense vectors."""
    if not texts:
        return []

    model = _get_model()
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=False,
        normalize_embeddings=True,
    )
    return embeddings.tolist()


def embed_single(text: str) -> List[float]:
    """Encode a single text string."""
    model = _get_model()
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding.tolist()


def compute_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Cosine similarity between two vectors (assumed normalised)."""
    a = np.array(vec_a)
    b = np.array(vec_b)
    return float(np.dot(a, b))
