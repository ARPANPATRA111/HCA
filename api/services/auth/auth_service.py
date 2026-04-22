"""
Auth service — registration, login, token refresh, password management, RBAC.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Optional

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.config import get_settings
from api.core.exceptions import (
    AccountLockedException,
    ConflictException,
    UnauthorizedException,
    ValidationException,
)
from api.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    revoke_token,
    validate_password_strength,
    verify_password,
)
from api.models.audit_log import AuditLog
from api.models.tenant import Tenant
from api.models.user import User

settings = get_settings()

ROLE_PERMISSIONS = {
    "ADMIN": [
        "documents:read", "documents:write", "documents:delete",
        "queries:read", "queries:write",
        "reports:read", "reports:generate", "reports:delete",
        "users:read", "users:write", "users:delete",
        "audit:read", "settings:write", "analytics:read",
    ],
    "COMPLIANCE_OFFICER": [
        "documents:read", "documents:write", "documents:delete",
        "queries:read", "queries:write",
        "reports:read", "reports:generate", "reports:delete",
        "analytics:read",
    ],
    "AUDITOR": [
        "documents:read",
        "queries:read", "queries:write",
        "reports:read", "reports:generate", "reports:delete",
        "audit:read", "analytics:read",
    ],
}

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION = timedelta(minutes=15)


async def register_user(
    db: AsyncSession,
    email: str,
    password: str,
    full_name: str,
    organization_name: str,
    role: str = "COMPLIANCE_OFFICER",
) -> dict:
    """Register a new user and create/attach to an organization (tenant)."""
    # Validate password strength
    pwd_errors = validate_password_strength(password)
    if pwd_errors:
        raise ValidationException("Password does not meet requirements", {"errors": pwd_errors})

    # Check if email is already taken
    existing = await db.execute(select(User).where(User.email == email))
    if existing.scalar_one_or_none():
        raise ConflictException("An account with this email already exists")

    # Find or create tenant
    tenant_result = await db.execute(select(Tenant).where(Tenant.name == organization_name))
    tenant = tenant_result.scalar_one_or_none()

    if not tenant:
        tenant = Tenant(name=organization_name, settings={"pii_redaction_mode": settings.PII_REDACTION_MODE})
        db.add(tenant)
        await db.flush()

    permissions = ROLE_PERMISSIONS.get(role, ROLE_PERMISSIONS["COMPLIANCE_OFFICER"])

    user = User(
        tenant_id=tenant.id,
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name,
        role=role,
        permissions=permissions,
        is_active=True,
    )
    db.add(user)
    await db.flush()

    # Create tokens
    token_data = {
        "sub": str(user.id),
        "tid": str(tenant.id),
        "email": user.email,
        "role": user.role,
        "permissions": permissions,
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    # Audit log
    audit = AuditLog(
        tenant_id=tenant.id,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        action="USER_CREATED",
        resource_type="USER",
        resource_id=user.id,
        details={"registration": True},
    )
    db.add(audit)

    logger.info("User registered", extra={"user_id": str(user.id), "tenant_id": str(tenant.id)})

    return {
        "user": user,
        "tenant": tenant,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }


async def login_user(db: AsyncSession, email: str, password: str, ip_address: Optional[str] = None) -> dict:
    """Authenticate user and return JWT tokens."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user:
        raise UnauthorizedException("Invalid email or password")

    # Check lockout
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise AccountLockedException()

    if not user.is_active:
        raise UnauthorizedException("Account is deactivated")

    if not verify_password(password, user.hashed_password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = datetime.now(timezone.utc) + LOCKOUT_DURATION
            logger.warning("Account locked due to failed attempts", extra={"email": email})
        await db.flush()
        raise UnauthorizedException("Invalid email or password")

    # Success — reset counters
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login = datetime.now(timezone.utc)
    await db.flush()

    permissions = ROLE_PERMISSIONS.get(user.role, [])
    token_data = {
        "sub": str(user.id),
        "tid": str(user.tenant_id),
        "email": user.email,
        "role": user.role,
        "permissions": permissions,
    }
    access_token = create_access_token(token_data)
    refresh_token = create_refresh_token(token_data)

    # Audit
    audit = AuditLog(
        tenant_id=user.tenant_id,
        user_id=user.id,
        user_email=user.email,
        user_role=user.role,
        action="USER_LOGIN",
        ip_address=ip_address,
    )
    db.add(audit)

    return {
        "user": user,
        "access_token": access_token,
        "refresh_token": refresh_token,
    }


async def refresh_access_token(db: AsyncSession, refresh_token_str: str) -> dict:
    """Issue a new access token using a valid refresh token."""
    try:
        payload = decode_token(refresh_token_str)
    except ValueError:
        raise UnauthorizedException("Invalid refresh token")

    if payload.get("type") != "refresh":
        raise UnauthorizedException("Invalid token type")

    user_id = payload.get("sub")
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise UnauthorizedException("User not found or inactive")

    permissions = ROLE_PERMISSIONS.get(user.role, [])
    token_data = {
        "sub": str(user.id),
        "tid": str(user.tenant_id),
        "email": user.email,
        "role": user.role,
        "permissions": permissions,
    }
    new_access = create_access_token(token_data)

    return {"access_token": new_access, "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60}


async def logout_user(access_token: str, refresh_token_str: Optional[str] = None) -> None:
    """Revoke tokens."""
    await revoke_token(access_token)
    if refresh_token_str:
        try:
            await revoke_token(refresh_token_str)
        except ValueError:
            pass


async def get_user_by_id(db: AsyncSession, user_id: str) -> Optional[User]:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()
