"""Async Redis client factory."""

from __future__ import annotations

from redis.asyncio import Redis, from_url


def create_redis_client(redis_url: str, *, timeout_seconds: float = 2.0) -> Redis:
    """Create a configured async Redis client with explicit connect/socket timeouts."""
    return from_url(
        redis_url,
        socket_connect_timeout=timeout_seconds,
        socket_timeout=timeout_seconds,
        decode_responses=True,
    )
