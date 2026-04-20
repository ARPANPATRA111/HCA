"""Report model — tracks generated compliance reports."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import relationship

from api.models.base import BaseModel


class Report(BaseModel):
    __tablename__ = "reports"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    generated_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(500), nullable=False)
    report_type = Column(String(50), nullable=False)  # EXECUTIVE_SUMMARY | DETAILED_AUDIT | GAP_ANALYSIS | CUSTOM
    s3_key = Column(String(1024), nullable=True)
    file_format = Column(String(10), default="pdf")  # pdf | txt
    config = Column(JSON, default=dict)
    status = Column(String(30), default="GENERATING")  # GENERATING | READY | FAILED

    # Relationships
    tenant = relationship("Tenant", back_populates="reports")
    generated_by_user = relationship("User", back_populates="reports")
