"""Immutable audit log — INSERT-only compliance-grade entries."""

from __future__ import annotations

from sqlalchemy import Column, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID

from api.models.base import BaseModel


class AuditLog(BaseModel):
    __tablename__ = "audit_logs"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_email = Column(String(320), nullable=True)
    user_role = Column(String(50), nullable=True)
    action = Column(String(50), nullable=False, index=True)
    # DOCUMENT_UPLOADED, DOCUMENT_ACCESSED, DOCUMENT_DELETED, QUERY_SUBMITTED,
    # REPORT_GENERATED, REPORT_DOWNLOADED, USER_LOGIN, USER_LOGOUT,
    # SETTINGS_CHANGED, USER_CREATED
    resource_type = Column(String(50), nullable=True)
    resource_id = Column(UUID(as_uuid=True), nullable=True)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(Text, nullable=True)
    details = Column(JSON, default=dict)
    request_id = Column(String(64), nullable=True)
