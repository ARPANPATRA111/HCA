"""
Admin services — user management, audit log access, analytics.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.exceptions import ConflictException, NotFoundException
from api.core.security import hash_password
from api.models.audit_log import AuditLog
from api.models.document import Document
from api.models.query import Query
from api.models.report import Report
from api.models.user import User
from api.services.auth.auth_service import ROLE_PERMISSIONS


def _active_document_filters(tenant_id: str):
    return [
        Document.tenant_id == tenant_id,
        Document.is_deleted == False,
        Document.filename.not_ilike(".tmp%"),
        Document.filename.not_ilike("~$%"),
    ]


# ── User management ─────────────────────────────────────────────────────


async def list_users(
    db: AsyncSession,
    tenant_id: str,
    page: int = 1,
    page_size: int = 20,
) -> tuple[List[User], int]:
    count_stmt = select(func.count()).select_from(User).where(User.tenant_id == tenant_id)
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = (
        select(User)
        .where(User.tenant_id == tenant_id)
        .order_by(User.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all()), total


async def create_user(
    db: AsyncSession,
    tenant_id: str,
    email: str,
    password: str,
    full_name: str,
    role: str = "COMPLIANCE_OFFICER",
) -> User:
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise ConflictException("Email already in use")

    user = User(
        tenant_id=tenant_id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
        permissions=ROLE_PERMISSIONS.get(role, []),
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


async def update_user(
    db: AsyncSession,
    tenant_id: str,
    user_id: str,
    updates: Dict[str, Any],
) -> User:
    result = await db.execute(select(User).where(User.id == user_id, User.tenant_id == tenant_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundException("User not found")

    if "full_name" in updates and updates["full_name"] is not None:
        user.full_name = updates["full_name"]
    if "role" in updates and updates["role"] is not None:
        user.role = updates["role"]
        user.permissions = ROLE_PERMISSIONS.get(updates["role"], [])
    if "is_active" in updates and updates["is_active"] is not None:
        user.is_active = updates["is_active"]

    await db.flush()
    return user


async def delete_user(db: AsyncSession, tenant_id: str, user_id: str) -> None:
    result = await db.execute(select(User).where(User.id == user_id, User.tenant_id == tenant_id))
    user = result.scalar_one_or_none()
    if not user:
        raise NotFoundException("User not found")
    user.is_active = False  # Soft delete
    await db.flush()


# ── Audit logs ───────────────────────────────────────────────────────────


async def get_audit_logs(
    db: AsyncSession,
    tenant_id: str,
    page: int = 1,
    page_size: int = 50,
    action: Optional[str] = None,
) -> tuple[List[AuditLog], int]:
    base = select(AuditLog).where(AuditLog.tenant_id == tenant_id)
    if action:
        base = base.where(AuditLog.action == action)

    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = base.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(stmt)
    return list(result.scalars().all()), total


# ── Analytics ────────────────────────────────────────────────────────────


async def get_analytics(db: AsyncSession, tenant_id: str) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)

    total_docs = (await db.execute(
        select(func.count()).select_from(Document).where(*_active_document_filters(tenant_id))
    )).scalar() or 0

    total_queries = (await db.execute(
        select(func.count()).select_from(Query).where(Query.tenant_id == tenant_id)
    )).scalar() or 0

    total_users = (await db.execute(
        select(func.count()).select_from(User).where(User.tenant_id == tenant_id)
    )).scalar() or 0

    total_reports = (await db.execute(
        select(func.count()).select_from(Report).where(Report.tenant_id == tenant_id)
    )).scalar() or 0

    avg_confidence = (await db.execute(
        select(func.avg(Query.confidence_score)).where(Query.tenant_id == tenant_id)
    )).scalar()

    queries_today = (await db.execute(
        select(func.count()).select_from(Query).where(
            Query.tenant_id == tenant_id,
            Query.created_at >= today_start,
        )
    )).scalar() or 0

    docs_this_week = (await db.execute(
        select(func.count()).select_from(Document).where(
            *_active_document_filters(tenant_id),
            Document.created_at >= week_start,
        )
    )).scalar() or 0

    return {
        "total_documents": total_docs,
        "total_queries": total_queries,
        "total_users": total_users,
        "total_reports": total_reports,
        "avg_confidence_score": round(float(avg_confidence), 3) if avg_confidence else None,
        "queries_today": queries_today,
        "documents_this_week": docs_this_week,
    }
