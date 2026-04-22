"""
Admin router — user management, audit logs, analytics (ADMIN-only).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.dependencies import get_db, require_role
from api.schemas.admin import (
    AdminUserResponse,
    AnalyticsResponse,
    AuditLogListResponse,
    AuditLogResponse,
    CreateUserRequest,
    UpdateUserRequest,
)
from api.schemas.common import MessageResponse
from api.services.admin.admin_service import (
    create_user,
    delete_user,
    get_analytics,
    get_audit_logs,
    list_users,
    update_user,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get("/users")
async def admin_list_users(
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    users, total = await list_users(db, current_user["tid"], page, page_size)
    return {
        "items": [
            AdminUserResponse(
                id=str(u.id),
                email=u.email,
                full_name=u.full_name,
                role=u.role,
                is_active=u.is_active,
                last_login=u.last_login,
                created_at=u.created_at,
            )
            for u in users
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("/users", response_model=AdminUserResponse, status_code=201)
async def admin_create_user(
    body: CreateUserRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    user = await create_user(
        db, current_user["tid"], body.email, body.password, body.full_name, body.role
    )
    await db.commit()
    return AdminUserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        last_login=user.last_login,
        created_at=user.created_at,
    )


@router.patch("/users/{user_id}", response_model=AdminUserResponse)
async def admin_update_user(
    user_id: str,
    body: UpdateUserRequest,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    user = await update_user(db, current_user["tid"], user_id, body.model_dump(exclude_unset=True))
    await db.commit()
    return AdminUserResponse(
        id=str(user.id),
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        last_login=user.last_login,
        created_at=user.created_at,
    )


@router.delete("/users/{user_id}", response_model=MessageResponse)
async def admin_delete_user(
    user_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    await delete_user(db, current_user["tid"], user_id)
    await db.commit()
    return MessageResponse(message="User deactivated")


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def admin_audit_logs(
    page: int = 1,
    page_size: int = 50,
    action: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    logs, total = await get_audit_logs(db, current_user["tid"], page, page_size, action)
    return AuditLogListResponse(
        items=[
            AuditLogResponse(
                id=str(log.id),
                user_email=log.user_email,
                user_role=log.user_role,
                action=log.action,
                resource_type=log.resource_type,
                resource_id=str(log.resource_id) if log.resource_id else None,
                ip_address=log.ip_address,
                details=log.details or {},
                request_id=log.request_id,
                created_at=log.created_at,
            )
            for log in logs
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/analytics", response_model=AnalyticsResponse)
async def admin_analytics(
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(require_role("ADMIN")),
):
    data = await get_analytics(db, current_user["tid"])
    return AnalyticsResponse(**data)
