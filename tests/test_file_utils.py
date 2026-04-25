"""
Unit tests for file utilities.
"""

from api.utils.file_utils import compute_content_hash, validate_file


class TestValidateFile:
    def test_valid_pdf_extension(self):
        content = b"%PDF-1.4\nmock pdf content"
        is_valid, file_type, error = validate_file(content, "report.pdf")
        assert is_valid
        assert file_type == "pdf"
        assert error == ""

    def test_valid_txt_extension(self):
        is_valid, file_type, error = validate_file(b"compliance notes", "notes.txt")
        assert is_valid
        assert file_type == "txt"
        assert error == ""

    def test_invalid_extension(self):
        is_valid, file_type, error = validate_file(b"binary", "malware.exe")
        assert not is_valid
        assert error is not None

    def test_file_too_large(self):
        large_content = b"a" * (100 * 1024 * 1024)
        is_valid, file_type, error = validate_file(large_content, "huge.pdf")
        assert not is_valid
        assert "size" in error.lower() or "large" in error.lower()

    def test_hidden_temp_file_rejected(self):
        is_valid, file_type, error = validate_file(b"ignore me", ".tmp-demo.txt")
        assert not is_valid
        assert file_type == "unknown"
        assert "temporary" in error.lower()


class TestComputeContentHash:
    def test_deterministic(self):
        data = b"Hello Healthcare Compliance World"
        h1 = compute_content_hash(data)
        h2 = compute_content_hash(data)
        assert h1 == h2

    def test_different_content(self):
        h1 = compute_content_hash(b"content A")
        h2 = compute_content_hash(b"content B")
        assert h1 != h2

    def test_returns_hex_string(self):
        h = compute_content_hash(b"test")
        assert isinstance(h, str)
        assert len(h) == 64  # SHA-256 hex digest
