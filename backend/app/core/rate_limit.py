"""Redis-backed sliding-window rate limiter and concurrency controls."""

from __future__ import annotations

import logging
import secrets
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

from fastapi import status
from redis.asyncio import Redis

from app.core.errors import InferFlowError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateLimitResult:
    """Result of evaluating a sliding-window rate limit check."""

    allowed: bool
    limit: int
    remaining: int
    retry_after_seconds: int


class SlidingWindowRateLimiter:
    """Redis sorted-set sliding-window limiter with configurable fail-closed behavior."""

    def __init__(
        self,
        redis_client: Redis | None,
        *,
        enabled: bool = True,
        fail_open: bool = False,
    ) -> None:
        self.redis = redis_client
        self.enabled = enabled
        self.fail_open = fail_open

    async def check(
        self,
        *,
        bucket_key: str,
        limit: int,
        window_seconds: int = 60,
    ) -> RateLimitResult:
        """Record a request hit and return whether it stays within limit."""
        if not self.enabled:
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=limit,
                retry_after_seconds=0,
            )
        if self.redis is None:
            return self._handle_backend_unavailable(limit=limit, window_seconds=window_seconds)

        now_ms = int(time.time() * 1000)
        window_start_ms = now_ms - (window_seconds * 1000)
        member = f"{now_ms}:{secrets.token_hex(6)}"
        redis_key = f"ratelimit:{bucket_key}"

        try:
            pipeline = self.redis.pipeline(transaction=True)
            pipeline.zremrangebyscore(redis_key, 0, window_start_ms)
            pipeline.zadd(redis_key, {member: now_ms})
            pipeline.zcard(redis_key)
            pipeline.expire(redis_key, window_seconds + 5)
            results: list[Any] = await pipeline.execute()
            count = int(results[2])
        except Exception as exc:
            logger.warning(
                "Rate limiter Redis operation failed",
                extra={"error_type": type(exc).__name__},
            )
            return self._handle_backend_unavailable(limit=limit, window_seconds=window_seconds)

        if count > limit:
            return RateLimitResult(
                allowed=False,
                limit=limit,
                remaining=0,
                retry_after_seconds=window_seconds,
            )
        return RateLimitResult(
            allowed=True,
            limit=limit,
            remaining=max(0, limit - count),
            retry_after_seconds=0,
        )

    def _handle_backend_unavailable(self, *, limit: int, window_seconds: int) -> RateLimitResult:
        if self.fail_open:
            return RateLimitResult(
                allowed=True,
                limit=limit,
                remaining=limit,
                retry_after_seconds=0,
            )
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="rate_limiter_unavailable",
            message="Rate limiting service is temporarily unavailable.",
            retryable=True,
            headers={"Retry-After": str(min(window_seconds, 5))},
        )


@asynccontextmanager
async def acquire_concurrency_lock(
    redis_client: Redis | None,
    *,
    lock_key: str,
    ttl_seconds: int = 60,
) -> AsyncIterator[bool]:
    """Best-effort distributed lock using Redis SET NX EX with safe Lua-free token check."""
    if redis_client is None:
        yield True
        return
    token = secrets.token_hex(12)
    full_key = f"lock:{lock_key}"
    acquired = False
    try:
        acquired = bool(await redis_client.set(full_key, token, ex=ttl_seconds, nx=True))
    except Exception as exc:
        logger.warning(
            "Concurrency lock acquisition failed",
            extra={"error_type": type(exc).__name__},
        )
        yield True
        return
    try:
        yield acquired
    finally:
        if acquired:
            try:
                current = await redis_client.get(full_key)
                if current == token:
                    await redis_client.delete(full_key)
            except Exception as exc:
                logger.warning(
                    "Concurrency lock release failed",
                    extra={"error_type": type(exc).__name__},
                )
