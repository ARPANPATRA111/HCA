"""Admin request / response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field


class CreateUserRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=1, max_length=255)
    role: str = Field(default="COMPLIANCE_OFFICER", pattern=r"^(ADMIN|COMPLIANCE_OFFICER|AUDITOR)$")


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255)
    role: Optional[str] = Field(None, pattern=r"^(ADMIN|COMPLIANCE_OFFICER|AUDITOR)$")
    is_active: Optional[bool] = None


class AdminUserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    last_login: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogResponse(BaseModel):
    id: str
    user_email: Optional[str]
    user_role: Optional[str]
    action: str
    resource_type: Optional[str]
    resource_id: Optional[str]
    ip_address: Optional[str]
    details: Dict[str, Any]
    request_id: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    items: List[AuditLogResponse]
    total: int
    page: int
    page_size: int


class AnalyticsResponse(BaseModel):
    total_documents: int
    total_queries: int
    total_users: int
    total_reports: int
    avg_confidence_score: Optional[float]
    queries_today: int
    documents_this_week: int
