"""
File processor — text extraction from PDF, DOCX, TXT, CSV.
Uses PyMuPDF for PDFs, python-docx for DOCX.
"""

from __future__ import annotations

import csv
import io
from typing import List, Optional

import fitz  # PyMuPDF
from docx import Document as DocxDocument
from loguru import logger


def extract_text_from_pdf(content: bytes) -> List[dict]:
    """Extract text and metadata page-by-page from a PDF."""
    pages = []
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        for page_num, page in enumerate(doc, 1):
            text = page.get_text("text")
            pages.append({
                "page_number": page_num,
                "text": text.strip(),
                "char_count": len(text),
            })
        doc.close()
    except Exception as exc:
        logger.error(f"PDF extraction failed: {exc}")
        raise
    return pages


def extract_text_from_docx(content: bytes) -> List[dict]:
    """Extract text from DOCX by paragraph."""
    try:
        doc = DocxDocument(io.BytesIO(content))
        full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        return [{"page_number": 1, "text": full_text, "char_count": len(full_text)}]
    except Exception as exc:
        logger.error(f"DOCX extraction failed: {exc}")
        raise


def extract_text_from_txt(content: bytes) -> List[dict]:
    """Plain-text extraction with encoding detection."""
    for encoding in ("utf-8", "latin-1", "cp1252"):
        try:
            text = content.decode(encoding)
            return [{"page_number": 1, "text": text.strip(), "char_count": len(text)}]
        except UnicodeDecodeError:
            continue
    return [{"page_number": 1, "text": content.decode("utf-8", errors="replace"), "char_count": len(content)}]


def extract_text_from_csv(content: bytes) -> List[dict]:
    """Extract CSV rows as structured text."""
    text = content.decode("utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    combined = "\n".join([", ".join(row) for row in rows])
    return [{"page_number": 1, "text": combined, "char_count": len(combined)}]


def extract_text(content: bytes, file_type: str) -> List[dict]:
    """Dispatcher: extract text from content based on file type."""
    extractors = {
        "pdf": extract_text_from_pdf,
        "docx": extract_text_from_docx,
        "txt": extract_text_from_txt,
        "csv": extract_text_from_csv,
    }
    extractor = extractors.get(file_type)
    if not extractor:
        raise ValueError(f"Unsupported file type: {file_type}")
    pages = extractor(content)
    logger.info(f"Extracted {sum(p['char_count'] for p in pages)} chars from {file_type} ({len(pages)} pages)")
    return pages
