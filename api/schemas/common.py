"""Common response schemas shared across the API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, List, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ErrorDetail(BaseModel):
    code: str
    message: str
    trace_id: Optional[str] = None
    timestamp: Optional[datetime] = None
    details: dict[str, Any] = {}


class ErrorResponse(BaseModel):
    error: ErrorDetail


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int


class HealthCheckResponse(BaseModel):
    status: str = "healthy"
    version: str
    services: dict[str, str]
    uptime_seconds: float
    timestamp: str


class MessageResponse(BaseModel):
    message: str
