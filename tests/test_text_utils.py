"""
Unit tests for text utilities.
"""

import pytest

from api.utils.text_utils import clean_text, tokenize_for_bm25, extract_sentences, compute_text_stats


class TestCleanText:
    def test_basic_cleaning(self):
        assert clean_text("  Hello   World  ") == "Hello World"

    def test_removes_control_chars(self):
        result = clean_text("Hello\x00World\x01!")
        assert "\x00" not in result
        assert "\x01" not in result

    def test_empty_string(self):
        assert clean_text("") == ""


class TestTokenizeForBm25:
    def test_basic_tokenization(self):
        tokens = tokenize_for_bm25("HIPAA compliance requirements for healthcare")
        assert isinstance(tokens, list)
        assert len(tokens) > 0
        # All tokens should be lowercase
        for t in tokens:
            assert t == t.lower()

    def test_empty_string(self):
        assert tokenize_for_bm25("") == []


class TestExtractSentences:
    def test_basic_sentences(self):
        text = "First sentence. Second sentence. Third sentence."
        sentences = extract_sentences(text)
        assert len(sentences) >= 2

    def test_empty_string(self):
        assert extract_sentences("") == []


class TestComputeTextStats:
    def test_stats(self):
        text = "Hello world. This is a test document with multiple words."
        stats = compute_text_stats(text)
        assert "char_count" in stats
        assert "word_count" in stats
        assert stats["word_count"] > 0
        assert stats["char_count"] > 0
