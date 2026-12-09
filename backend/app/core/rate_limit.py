from app.core.errors import AppError
from app.core.redis_client import cache_client


async def enforce_rate_limit(bucket: str, identifier: str, limit: int, window_seconds: int) -> None:
    """Sliding/fixed window rate limiter backed by Redis (or in-memory fallback)."""
    key = f"ratelimit:{bucket}:{identifier}"
    count, retry_after = await cache_client.incr_with_ttl(key, window_seconds)
    if count > limit:
        raise AppError(
            error_code="RATE_LIMITED",
            message="Too many requests. Please try again later.",
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )
