"""Chunk model — stores text segments with metadata and vector references."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import relationship

from api.models.base import BaseModel


class Chunk(BaseModel):
    __tablename__ = "chunks"

    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    original_text = Column(Text, nullable=False)
    contextual_text = Column(Text, nullable=True)  # Prepended contextual summary
    page_number = Column(Integer, nullable=True)
    section_title = Column(String(500), nullable=True)
    chunk_index = Column(Integer, nullable=False)
    parent_chunk_id = Column(UUID(as_uuid=True), ForeignKey("chunks.id", ondelete="SET NULL"), nullable=True)
    vector_id = Column(String(255), nullable=True)  # ID in the vector store
    word_count = Column(Integer, default=0)
    chunk_metadata = Column("metadata", JSON, default=dict)

    # Relationships
    document = relationship("Document", back_populates="chunks")
    parent_chunk = relationship("Chunk", remote_side="Chunk.id")
