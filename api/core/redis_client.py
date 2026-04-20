"""
Redis client: connection pool, cache helpers, rate-limit counters.
"""

from __future__ import annotations

import json
from typing import Any, Optional

import redis.asyncio as aioredis

from api.core.config import get_settings

settings = get_settings()

_pool: Optional[aioredis.Redis] = None


async def get_redis() -> aioredis.Redis:
    global _pool
    if _pool is None:
        _pool = aioredis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            max_connections=50,
        )
    return _pool


async def close_redis() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


# ── Cache helpers ──


async def cache_get(key: str) -> Optional[Any]:
    r = await get_redis()
    raw = await r.get(key)
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return raw


async def cache_set(key: str, value: Any, ttl: int = 3600) -> None:
    r = await get_redis()
    await r.set(key, json.dumps(value, default=str), ex=ttl)


async def cache_delete(key: str) -> None:
    r = await get_redis()
    await r.delete(key)


# ── Token blacklist ──


async def blacklist_token(jti: str, ttl: int) -> None:
    r = await get_redis()
    await r.set(f"token_blacklist:{jti}", "1", ex=ttl)


async def is_token_blacklisted(jti: str) -> bool:
    r = await get_redis()
    return await r.exists(f"token_blacklist:{jti}") > 0


# ── Rate limiting (sliding window) ──


async def check_rate_limit(tenant_id: str, endpoint: str, limit: int, window: int = 60) -> tuple[bool, int]:
    """Return (allowed, remaining). Window is in seconds."""
    r = await get_redis()
    import time

    key = f"ratelimit:{tenant_id}:{endpoint}"
    now = time.time()
    pipe = r.pipeline()
    pipe.zremrangebyscore(key, 0, now - window)
    pipe.zadd(key, {str(now): now})
    pipe.zcard(key)
    pipe.expire(key, window)
    results = await pipe.execute()
    count = results[2]
    allowed = count <= limit
    remaining = max(0, limit - count)
    return allowed, remaining
