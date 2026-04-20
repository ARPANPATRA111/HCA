"""Document model with processing status tracking."""

from __future__ import annotations

from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import relationship

from api.models.base import BaseModel


class Document(BaseModel):
    __tablename__ = "documents"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(20), nullable=False)  # pdf, docx, txt, csv
    file_size_bytes = Column(Integer, nullable=False)
    content_hash = Column(String(64), nullable=False, index=True)  # SHA-256
    status = Column(String(30), nullable=False, default="UPLOADING")
    # UPLOADING | PROCESSING | CHUNKING | INDEXING | READY | FAILED
    s3_key = Column(String(1024), nullable=False)
    page_count = Column(Integer, default=0)
    chunk_count = Column(Integer, default=0)
    compliance_category = Column(String(50), default="GENERAL")  # HIPAA | GDPR | SOC2 | GENERAL
    pii_summary = Column(JSON, default=dict)
    doc_metadata = Column("metadata", JSON, default=dict)
    error_message = Column(Text, nullable=True)
    is_deleted = Column(Boolean, default=False, nullable=False)

    # Relationships
    tenant = relationship("Tenant", back_populates="documents")
    uploaded_by_user = relationship("User", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")
