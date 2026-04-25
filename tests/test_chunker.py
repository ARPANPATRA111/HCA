"""Unit tests for the chunker module."""

from api.services.ingestion.chunker import chunk_text, detect_section_title


class TestChunker:
    def test_basic_chunking(self):
        text = " ".join([f"Sentence number {i}." for i in range(100)])
        chunks = chunk_text(text, chunk_size=200, chunk_overlap=50)
        assert len(chunks) > 1
        for chunk in chunks:
            assert len(chunk["text"]) > 0
            assert "index" in chunk

    def test_short_text_single_chunk(self):
        text = "This is a short compliance document."
        chunks = chunk_text(text, chunk_size=1000, chunk_overlap=100)
        assert len(chunks) == 1
        assert chunks[0]["text"] == text

    def test_empty_text(self):
        chunks = chunk_text("", chunk_size=500, chunk_overlap=50)
        assert len(chunks) == 0

    def test_chunk_indices_sequential(self):
        text = " ".join([f"Paragraph {i} with some content here." for i in range(50)])
        chunks = chunk_text(text, chunk_size=100, chunk_overlap=20)
        for i, chunk in enumerate(chunks):
            assert chunk["index"] == i

    def test_detects_title_case_heading(self):
        text = "Administrative Safeguards\nThe compliance officer must review user access rights quarterly."
        assert detect_section_title(text) == "Administrative Safeguards"
