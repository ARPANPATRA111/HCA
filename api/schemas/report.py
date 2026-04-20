"""Report request / response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReportRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=500)
    report_type: str = Field(default="compliance_summary", min_length=1, max_length=50)
    document_ids: List[str] = Field(default_factory=list)
    compliance_framework: Optional[str] = None
    custom_questions: Optional[List[str]] = None
    file_format: str = Field(default="pdf", pattern=r"^(txt|pdf)$")
    config: Dict[str, Any] = Field(default_factory=dict)


class ReportResponse(BaseModel):
    id: str
    title: str
    report_type: str
    status: str
    file_format: str
    created_at: datetime
    download_url: Optional[str] = None
    task_id: Optional[str] = None

    class Config:
        from_attributes = True


class ReportListItem(BaseModel):
    id: str
    title: str
    report_type: str
    status: str
    file_format: str
    created_at: datetime
    download_url: Optional[str] = None

    class Config:
        from_attributes = True


class ReportListResponse(BaseModel):
    items: List[ReportListItem]
    total: int
    page: int
    page_size: int
