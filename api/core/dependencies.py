"""
FastAPI dependency injection: get_db, get_current_user, require_role, get_tenant_id.
"""

from __future__ import annotations

from typing import List

from fastapi import Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.database import get_async_session
from api.core.exceptions import ForbiddenException, UnauthorizedException
from api.core.security import decode_token, is_revoked


async def get_db(session: AsyncSession = Depends(get_async_session)):
    return session


async def get_current_user(request: Request, authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedException("Missing or invalid authorization header")

    token = authorization[7:]
    try:
        payload = decode_token(token)
    except ValueError:
        raise UnauthorizedException("Invalid or expired token")

    if payload.get("type") != "access":
        raise UnauthorizedException("Invalid token type")

    if await is_revoked(token):
        raise UnauthorizedException("Token has been revoked")

    return {
        "user_id": payload.get("sub"),
        "sub": payload.get("sub"),          # alias used by routers
        "tenant_id": payload.get("tid"),
        "tid": payload.get("tid"),          # alias used by routers
        "email": payload.get("email"),
        "role": payload.get("role"),
        "permissions": payload.get("permissions", []),
    }


async def get_tenant_id(current_user: dict = Depends(get_current_user)) -> str:
    tid = current_user.get("tenant_id")
    if not tid:
        raise UnauthorizedException("No tenant context found")
    return tid


def require_role(allowed_roles: List[str]):
    async def _check(current_user: dict = Depends(get_current_user)):
        if current_user.get("role") not in allowed_roles:
            raise ForbiddenException(f"Role '{current_user.get('role')}' is not authorized for this operation")
        return current_user
    return _check


def require_permission(permission: str):
    async def _check(current_user: dict = Depends(get_current_user)):
        if permission not in current_user.get("permissions", []):
            raise ForbiddenException(f"Missing permission: {permission}")
        return current_user
    return _check
