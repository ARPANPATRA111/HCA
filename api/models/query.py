"""Query model — stores compliance questions, answers, citations, and verification results."""

from __future__ import annotations

from sqlalchemy import Boolean, Column, Float, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import relationship

from api.models.base import BaseModel


class Query(BaseModel):
    __tablename__ = "queries"

    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    trace_id = Column(String(64), nullable=False, index=True)
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)
    confidence_score = Column(Float, nullable=True)
    confidence_level = Column(String(10), nullable=True)  # HIGH | MEDIUM | LOW
    citations = Column(JSON, default=list)
    verification_results = Column(JSON, default=dict)
    query_metadata = Column(JSON, default=dict)
    session_id = Column(String(64), nullable=True)

    # Relationships
    tenant = relationship("Tenant", back_populates="queries")
    user = relationship("User", back_populates="queries")
    feedbacks = relationship("QueryFeedback", back_populates="query", cascade="all, delete-orphan")


class QueryFeedback(BaseModel):
    __tablename__ = "query_feedbacks"

    query_id = Column(UUID(as_uuid=True), ForeignKey("queries.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    is_positive = Column(Boolean, nullable=False)
    comment = Column(Text, nullable=True)

    # Relationships
    query = relationship("Query", back_populates="feedbacks")
