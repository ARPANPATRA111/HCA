"""
File utility functions: type detection via magic bytes, SHA-256 hashing, size validation.
"""

from __future__ import annotations

import hashlib
import io

from api.core.config import get_settings

settings = get_settings()

ALLOWED_TYPES = {"pdf", "docx", "txt", "csv"}
TEMPORARY_FILENAME_PREFIXES = (".tmp", "~$", ".ds_store")
TEMPORARY_FILENAME_EXACT = {"thumbs.db", "desktop.ini"}

# Magic byte signatures for file type validation
MAGIC_BYTES = {
    b"%PDF": "pdf",
    b"PK\x03\x04": "docx",  # ZIP archive (DOCX is ZIP-based)
}


def detect_file_type(content: bytes, filename: str) -> str:
    """Detect file type via magic bytes with extension fallback."""
    for sig, ftype in MAGIC_BYTES.items():
        if content[:len(sig)] == sig:
            return ftype
    # Fallback to extension
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in ALLOWED_TYPES:
        return ext
    return "unknown"


def validate_file(content: bytes, filename: str) -> tuple[bool, str, str]:
    """Validate file type and size. Returns (valid, file_type, error_message)."""
    if is_temporary_system_filename(filename):
        return False, "unknown", "Temporary or hidden system files cannot be uploaded"

    file_type = detect_file_type(content, filename)
    if file_type not in ALLOWED_TYPES:
        return False, file_type, f"Unsupported file type: {file_type}. Allowed: {', '.join(ALLOWED_TYPES)}"

    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes:
        return False, file_type, f"File exceeds maximum size of {settings.MAX_FILE_SIZE_MB}MB"

    return True, file_type, ""


def compute_content_hash(content: bytes) -> str:
    """SHA-256 hash for deduplication."""
    return hashlib.sha256(content).hexdigest()


def is_temporary_system_filename(filename: str) -> bool:
    normalized = (filename or "").strip().lower()
    if not normalized:
        return True

    if normalized in TEMPORARY_FILENAME_EXACT:
        return True

    return normalized.startswith(TEMPORARY_FILENAME_PREFIXES)


def human_readable_size(size_bytes: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"
