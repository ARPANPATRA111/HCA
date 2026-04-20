"""Query request / response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class QueryFilters(BaseModel):
    document_ids: Optional[List[str]] = None
    compliance_category: Optional[str] = None
    date_range: Optional[Dict[str, str]] = None


class QueryOptions(BaseModel):
    top_k: int = Field(default=5, ge=1, le=20)
    enable_reranking: bool = True
    enable_verification: bool = True


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=2000)
    filters: Optional[QueryFilters] = None
    options: Optional[QueryOptions] = None


class QueryResponse(BaseModel):
    query_id: str
    question: str
    answer: str
    confidence: Dict[str, Any] = Field(default_factory=dict)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    verification: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class QueryHistoryItem(BaseModel):
    id: str
    question: str
    answer: Optional[str] = None
    confidence_score: Optional[float] = None
    confidence_level: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class QueryHistoryResponse(BaseModel):
    items: List[QueryHistoryItem]
    total: int
    page: int
    page_size: int


class FeedbackRequest(BaseModel):
    is_positive: bool
    comment: Optional[str] = Field(default=None, max_length=1000)
