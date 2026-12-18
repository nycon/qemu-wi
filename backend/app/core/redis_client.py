"""
Redis client for token blacklisting and caching.
"""

import redis.asyncio as aioredis

from app.core.config import settings

# Lazy-initialized Redis connection
_redis_pool: aioredis.Redis | None = None

TOKEN_BLACKLIST_PREFIX = "token:blacklist:"


async def get_redis() -> aioredis.Redis:
    """Get or create async Redis connection."""
    global _redis_pool
    if _redis_pool is None:
        _redis_pool = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_pool


async def blacklist_token(jti: str, ttl_seconds: int) -> None:
    """
    Add a token JTI to the blacklist with a TTL.
    The TTL should match the remaining time until the token expires.
    """
    r = await get_redis()
    key = f"{TOKEN_BLACKLIST_PREFIX}{jti}"
    await r.setex(key, ttl_seconds, "1")


async def is_token_blacklisted(jti: str) -> bool:
    """Check if a token JTI is blacklisted."""
    r = await get_redis()
    key = f"{TOKEN_BLACKLIST_PREFIX}{jti}"
    return await r.exists(key) > 0


async def incr_rate_limit(key: str, *, limit: int, window_seconds: int) -> bool:
    """Return True if the caller is still within the limit."""
    r = await get_redis()
    count = await r.incr(key)
    if count == 1:
        await r.expire(key, window_seconds)
    return int(count) <= limit


async def store_refresh_grace(old_jti: str, payload: dict, ttl_seconds: int = 20) -> None:
    import json

    r = await get_redis()
    await r.setex(f"token:refresh-grace:{old_jti}", ttl_seconds, json.dumps(payload))


async def get_refresh_grace(old_jti: str) -> dict | None:
    import json

    r = await get_redis()
    raw = await r.get(f"token:refresh-grace:{old_jti}")
    if not raw:
        return None
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


async def get_user_session_epoch(user_id: str) -> int:
    r = await get_redis()
    raw = await r.get(f"user:session-epoch:{user_id}")
    try:
        return int(raw or 0)
    except (TypeError, ValueError):
        return 0


async def bump_user_session_epoch(user_id: str) -> int:
    r = await get_redis()
    return int(await r.incr(f"user:session-epoch:{user_id}"))
