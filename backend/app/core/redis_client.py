import asyncio
import json
import logging
import time
from typing import Any

import redis.asyncio as redis_async

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class InMemoryCache:
    """In-memory Redis-compatible fallback for local dev and tests."""

    def __init__(self) -> None:
        self._store: dict[str, tuple[str, float | None]] = {}
        self._lock = asyncio.Lock()

    def _cleanup_key(self, key: str) -> None:
        entry = self._store.get(key)
        if entry is not None:
            _, expires_at = entry
            if expires_at is not None and time.monotonic() >= expires_at:
                del self._store[key]

    async def get(self, key: str) -> str | None:
        async with self._lock:
            self._cleanup_key(key)
            entry = self._store.get(key)
            return entry[0] if entry else None

    async def set(
        self,
        key: str,
        value: str,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool:
        async with self._lock:
            self._cleanup_key(key)
            if nx and key in self._store:
                return False
            expires_at = (time.monotonic() + ex) if ex is not None else None
            self._store[key] = (value, expires_at)
            return True

    async def delete(self, key: str) -> int:
        async with self._lock:
            return 1 if self._store.pop(key, None) is not None else 0

    async def incr_with_ttl(self, key: str, ttl_seconds: int) -> tuple[int, int]:
        async with self._lock:
            self._cleanup_key(key)
            now = time.monotonic()
            entry = self._store.get(key)
            if entry is None:
                expires_at = now + ttl_seconds
                self._store[key] = ("1", expires_at)
                return 1, ttl_seconds
            val = int(entry[0]) + 1
            expires_at = entry[1] if entry[1] is not None else (now + ttl_seconds)
            self._store[key] = (str(val), expires_at)
            remaining = max(1, int(expires_at - now))
            return val, remaining

    async def ping(self) -> bool:
        return True

    async def clear(self) -> None:
        async with self._lock:
            self._store.clear()


class CacheClient:
    def __init__(self) -> None:
        self._redis: redis_async.Redis | None = None
        self._memory = InMemoryCache()
        self._use_memory = False

    def _init_client(self) -> None:
        if self._redis is not None or self._use_memory:
            return
        settings = get_settings()
        if not settings.REDIS_URL or settings.REDIS_URL.startswith("memory://"):
            self._use_memory = True
            return
        self._redis = redis_async.from_url(settings.REDIS_URL, decode_responses=True)

    async def get(self, key: str) -> str | None:
        self._init_client()
        if self._use_memory or self._redis is None:
            return await self._memory.get(key)
        try:
            return await self._redis.get(key)
        except Exception:
            logger.warning("Redis unavailable; falling back to in-memory cache")
            self._use_memory = True
            return await self._memory.get(key)

    async def set(
        self,
        key: str,
        value: str,
        ex: int | None = None,
        nx: bool = False,
    ) -> bool:
        self._init_client()
        if self._use_memory or self._redis is None:
            return await self._memory.set(key, value, ex=ex, nx=nx)
        try:
            res = await self._redis.set(key, value, ex=ex, nx=nx)
            return bool(res)
        except Exception:
            logger.warning("Redis unavailable; falling back to in-memory cache")
            self._use_memory = True
            return await self._memory.set(key, value, ex=ex, nx=nx)

    async def delete(self, key: str) -> int:
        self._init_client()
        if self._use_memory or self._redis is None:
            return await self._memory.delete(key)
        try:
            return int(await self._redis.delete(key))
        except Exception:
            self._use_memory = True
            return await self._memory.delete(key)

    async def incr_with_ttl(self, key: str, ttl_seconds: int) -> tuple[int, int]:
        self._init_client()
        if self._use_memory or self._redis is None:
            return await self._memory.incr_with_ttl(key, ttl_seconds)
        try:
            count = int(await self._redis.incr(key))
            if count == 1:
                await self._redis.expire(key, ttl_seconds)
                return count, ttl_seconds
            ttl = int(await self._redis.ttl(key))
            if ttl < 0:
                await self._redis.expire(key, ttl_seconds)
                ttl = ttl_seconds
            return count, max(1, ttl)
        except Exception:
            self._use_memory = True
            return await self._memory.incr_with_ttl(key, ttl_seconds)

    async def get_json(self, key: str) -> Any | None:
        raw = await self.get(key)
        return json.loads(raw) if raw is not None else None

    async def set_json(self, key: str, value: Any, ex: int | None = None) -> bool:
        return await self.set(key, json.dumps(value), ex=ex)

    async def ping(self) -> bool:
        self._init_client()
        if self._use_memory or self._redis is None:
            return True
        try:
            return bool(await self._redis.ping())
        except Exception:
            return False

    async def reset_for_tests(self) -> None:
        await self._memory.clear()


cache_client = CacheClient()
