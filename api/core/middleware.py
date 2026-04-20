"""
Middleware stack: CORS, rate-limit, tenant context, logging, error handling, sanitization.
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from loguru import logger
from starlette.middleware.base import BaseHTTPMiddleware

from api.core.config import get_settings
from api.core.exceptions import EHCAException, RateLimitException
from api.core.logging_config import tenant_id_var, trace_id_var, user_id_var
from api.core.redis_client import check_rate_limit
from api.core.security import decode_token

settings = get_settings()


# ────────────────────────────────────────────────────────────────
# 1. Request-ID Middleware
# ────────────────────────────────────────────────────────────────
class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:16]}"
        trace_id_var.set(request_id)
        request.state.trace_id = request_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response


# ────────────────────────────────────────────────────────────────
# 2. Rate-Limit Middleware
# ────────────────────────────────────────────────────────────────
class RateLimitMiddleware(BaseHTTPMiddleware):
    ENDPOINT_LIMITS = {
        "/api/v1/documents/upload": ("upload", settings.RATE_LIMIT_UPLOAD),
        "/api/v1/query/ask": ("query", settings.RATE_LIMIT_QUERY),
        "/api/v1/query/ask/stream": ("query", settings.RATE_LIMIT_QUERY),
        "/api/v1/reports/generate": ("report", settings.RATE_LIMIT_REPORT),
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        tenant_id = getattr(request.state, "tenant_id", None)
        if not tenant_id:
            return await call_next(request)

        path = request.url.path
        endpoint_key, limit = self.ENDPOINT_LIMITS.get(path, ("default", settings.RATE_LIMIT_DEFAULT))

        try:
            allowed, remaining = await check_rate_limit(tenant_id, endpoint_key, limit)
        except Exception:
            return await call_next(request)

        if not allowed:
            raise RateLimitException(retry_after=60)

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response


# ────────────────────────────────────────────────────────────────
# 3. Authentication / Tenant Context Middleware
# ────────────────────────────────────────────────────────────────
PUBLIC_PATHS = {
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
    "/api/v1/health",
    "/docs",
    "/openapi.json",
    "/redoc",
}


class TenantContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        path = request.url.path
        if path in PUBLIC_PATHS or path.startswith("/docs") or path.startswith("/redoc"):
            return await call_next(request)

        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                payload = decode_token(token)
                request.state.user_id = payload.get("sub")
                request.state.tenant_id = payload.get("tid")
                request.state.user_email = payload.get("email")
                request.state.user_role = payload.get("role")
                request.state.permissions = payload.get("permissions", [])
                tenant_id_var.set(payload.get("tid", "-"))
                user_id_var.set(payload.get("sub", "-"))
            except ValueError:
                return JSONResponse(
                    status_code=401,
                    content={"error": {"code": "INVALID_TOKEN", "message": "Invalid or expired token"}},
                )
        return await call_next(request)


# ────────────────────────────────────────────────────────────────
# 4. Input Sanitization Middleware
# ────────────────────────────────────────────────────────────────
HTML_TAG_RE = re.compile(r"<[^>]+>")
SQL_INJECTION_PATTERNS = re.compile(
    r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|ALTER|CREATE|EXEC)\b.*\b(FROM|INTO|TABLE|WHERE|SET)\b)",
    re.IGNORECASE,
)


class InputSanitizationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if request.method in ("POST", "PUT", "PATCH"):
            content_type = request.headers.get("content-type", "")
            if "multipart/form-data" not in content_type:
                try:
                    body = await request.body()
                    body_str = body.decode("utf-8", errors="ignore")
                    if SQL_INJECTION_PATTERNS.search(body_str):
                        logger.warning("Potential SQL injection detected", extra={"body_preview": body_str[:200]})
                except Exception:
                    pass
        return await call_next(request)


# ────────────────────────────────────────────────────────────────
# 5. Request Logging Middleware
# ────────────────────────────────────────────────────────────────
class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        logger.info(
            f"{request.method} {request.url.path} → {response.status_code}",
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
                "client_ip": request.client.host if request.client else "-",
            },
        )
        response.headers["X-Response-Time"] = f"{duration_ms}ms"
        return response


# ────────────────────────────────────────────────────────────────
# 6. Error Handling Middleware
# ────────────────────────────────────────────────────────────────
class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        try:
            return await call_next(request)
        except EHCAException as exc:
            trace_id = getattr(request.state, "trace_id", "-")
            logger.warning(f"Business error: {exc.code}", extra={"code": exc.code, "details": exc.details})
            return JSONResponse(
                status_code=exc.status_code,
                content={
                    "error": {
                        "code": exc.code,
                        "message": exc.message,
                        "trace_id": trace_id,
                        "details": exc.details,
                    }
                },
            )
        except Exception as exc:
            trace_id = getattr(request.state, "trace_id", "-")
            logger.exception(f"Unhandled error: {exc}")
            return JSONResponse(
                status_code=500,
                content={
                    "error": {
                        "code": "INTERNAL_ERROR",
                        "message": "An unexpected error occurred. Please try again.",
                        "trace_id": trace_id,
                    }
                },
            )
