"""Document request / response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    task_id: Optional[str] = None


class DocumentStatusResponse(BaseModel):
    document_id: str
    status: str
    progress: int = 0
    chunk_count: int = 0
    processing_time_seconds: Optional[float] = None
    pii_summary: Dict[str, Any] = {}
    error_message: Optional[str] = None


class DocumentDetailResponse(BaseModel):
    id: str
    filename: str
    file_type: str
    file_size_bytes: int
    status: str
    page_count: int
    chunk_count: int
    compliance_category: str
    pii_summary: Dict[str, Any]
    metadata: Dict[str, Any]
    created_at: datetime
    uploaded_by: Optional[str] = None

    class Config:
        from_attributes = True


class DocumentListItem(BaseModel):
    id: str
    filename: str
    file_type: str
    file_size_bytes: int
    status: str
    page_count: int
    chunk_count: int
    compliance_category: str
    suggested_questions: List[str] = Field(default_factory=list)
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    items: List[DocumentListItem]
    total: int
    page: int
    page_size: int


class ChunkResponse(BaseModel):
    id: str
    chunk_index: int
    original_text: str
    contextual_text: Optional[str] = None
    page_number: Optional[int] = None
    section_title: Optional[str] = None
    word_count: int
    metadata: Dict[str, Any]

    class Config:
        from_attributes = True


class DocumentChunksResponse(BaseModel):
    document_id: str
    chunks: List[ChunkResponse]
    total_chunks: int
