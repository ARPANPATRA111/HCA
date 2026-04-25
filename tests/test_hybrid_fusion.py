"""
Unit tests for hybrid fusion (RRF).
"""

import pytest

from api.services.retrieval.hybrid_fusion import reciprocal_rank_fusion


class TestReciprocalRankFusion:
    def test_basic_fusion(self):
        vector_results = [
            {"chunk_id": "a", "score": 0.9},
            {"chunk_id": "b", "score": 0.8},
            {"chunk_id": "c", "score": 0.7},
        ]
        bm25_results = [
            {"chunk_id": "b", "score": 3.5},
            {"chunk_id": "d", "score": 2.1},
            {"chunk_id": "a", "score": 1.0},
        ]
        fused = reciprocal_rank_fusion(vector_results, bm25_results, k=60)
        assert len(fused) >= 3  # At least a, b, c, d
        # b appears in both lists at high positions, should rank high
        ids = [r["chunk_id"] for r in fused]
        assert "b" in ids
        assert "a" in ids

    def test_empty_inputs(self):
        fused = reciprocal_rank_fusion([], [])
        assert fused == []

    def test_single_source(self):
        vector_results = [{"chunk_id": "x", "score": 0.5}]
        fused = reciprocal_rank_fusion(vector_results, [])
        assert len(fused) == 1
        assert fused[0]["chunk_id"] == "x"

    def test_no_overlap(self):
        v = [{"chunk_id": "a", "score": 1.0}]
        b = [{"chunk_id": "b", "score": 1.0}]
        fused = reciprocal_rank_fusion(v, b)
        assert len(fused) == 2
