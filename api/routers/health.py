"""
Health check router.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.core.config import get_settings
from api.core.dependencies import get_db
from api.core.redis_client import get_redis
from api.schemas.common import HealthCheckResponse

router = APIRouter(tags=["Health"])

_start_time = time.time()


@router.get("/health", response_model=HealthCheckResponse)
async def health_check(db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    services = {}

    # Postgres
    try:
        await db.execute(text("SELECT 1"))
        services["database"] = "healthy"
    except Exception:
        services["database"] = "unhealthy"

    # Redis
    try:
        redis = await get_redis()
        await redis.ping()
        services["redis"] = "healthy"
    except Exception:
        services["redis"] = "unhealthy"

    overall = "healthy" if all(v == "healthy" for v in services.values()) else "degraded"

    return HealthCheckResponse(
        status=overall,
        version=settings.APP_VERSION,
        services=services,
        uptime_seconds=time.time() - _start_time,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
