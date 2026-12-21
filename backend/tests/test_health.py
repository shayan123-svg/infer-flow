"""Tests for /health/live and /health/ready endpoints."""

from __future__ import annotations

import asyncio
from collections.abc import Callable

from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient


async def test_health_live_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health/live")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["request_id"]
    assert response.headers["X-Request-ID"] == body["request_id"]


async def test_health_live_ignores_dependency_outages(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory(db_healthy=False, redis_healthy=False)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


async def test_health_ready_returns_200_when_both_healthy(client: AsyncClient) -> None:
    response = await client.get("/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"database": "ok", "redis": "ok"}
    assert body["request_id"]


async def test_health_ready_returns_503_when_db_down_without_leaking_dsn(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory(db_healthy=False, redis_healthy=True)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"] == {"database": "unavailable", "redis": "ok"}
    text = response.text
    assert "super-secret-db-pass" not in text
    assert "db.internal" not in text
    assert "postgresql+asyncpg" not in text


async def test_health_ready_returns_503_when_redis_down_without_leaking_dsn(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory(db_healthy=True, redis_healthy=False)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"] == {"database": "ok", "redis": "unavailable"}
    text = response.text
    assert "super-secret-redis-pass" not in text
    assert "redis.internal" not in text
    assert "redis://" not in text


async def test_health_ready_returns_503_when_both_down(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory(db_healthy=False, redis_healthy=False)
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unavailable"
    assert body["checks"] == {"database": "unavailable", "redis": "unavailable"}


async def test_health_ready_times_out_cleanly(
    app_factory: Callable[..., FastAPI],
) -> None:
    async def slow_ping() -> bool:
        await asyncio.sleep(5)
        return True

    app = app_factory(db_healthy=True, redis_healthy=True)
    app.state.redis_client.ping = slow_ping
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["checks"] == {"database": "ok", "redis": "unavailable"}
