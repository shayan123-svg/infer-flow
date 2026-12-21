"""Shared pytest fixtures for InferFlow backend unit tests."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated test settings with no external dependencies required."""
    return Settings(
        app_env="test",
        log_level="INFO",
        database_url=SecretStr(
            "postgresql+asyncpg://inferflow:super-secret-db-pass@db.internal:5432/inferflow"
        ),
        redis_url=SecretStr("redis://:super-secret-redis-pass@redis.internal:6379/0"),
        app_secret_key=SecretStr("test-app-secret-key-at-least-16-chars"),
        provider_encryption_key=SecretStr("dGVzdC1lbmNyeXB0aW9uLWtleS0zMi1ieXRlcw=="),
        provider_encryption_key_version="v1",
        frontend_origin=["http://localhost:3000"],
        allowed_hosts=["localhost", "127.0.0.1"],
        max_request_body_bytes=1024,
        health_check_timeout_seconds=0.5,
    )


def make_mock_engine(*, healthy: bool = True, exc: Exception | None = None) -> AsyncMock:
    """Create a mock AsyncEngine whose connect() executes SELECT 1 or raises."""
    conn = AsyncMock()
    if exc is not None:
        conn.execute.side_effect = exc
    elif not healthy:
        conn.execute.side_effect = RuntimeError(
            "connection failed to postgresql+asyncpg://inferflow:super-secret-db-pass@db.internal:5432/inferflow"
        )
    else:
        conn.execute.return_value = AsyncMock()

    connect_cm = AsyncMock()
    connect_cm.__aenter__.return_value = conn
    connect_cm.__aexit__.return_value = False

    engine = AsyncMock()
    engine.connect = lambda: connect_cm
    engine.dispose = AsyncMock()
    return engine


def make_mock_redis(*, healthy: bool = True, exc: Exception | None = None) -> AsyncMock:
    """Create a mock async Redis client whose ping() succeeds or raises."""
    redis_client = AsyncMock()
    if exc is not None:
        redis_client.ping.side_effect = exc
    elif not healthy:
        redis_client.ping.side_effect = ConnectionError(
            "Authentication failed on redis://:super-secret-redis-pass@redis.internal:6379/0"
        )
    else:
        redis_client.ping.return_value = True
    redis_client.aclose = AsyncMock()
    return redis_client


@pytest.fixture
def app_factory(test_settings: Settings) -> Callable[..., FastAPI]:
    """Return a factory creating FastAPI apps with mocked DB/Redis state."""

    def _create(
        *,
        settings: Settings | None = None,
        db_healthy: bool = True,
        redis_healthy: bool = True,
        db_exc: Exception | None = None,
        redis_exc: Exception | None = None,
    ) -> FastAPI:
        app = create_app(settings=settings or test_settings)
        app.state.db_engine = make_mock_engine(healthy=db_healthy, exc=db_exc)
        app.state.redis_client = make_mock_redis(healthy=redis_healthy, exc=redis_exc)
        return app

    return _create


@pytest.fixture
async def client(app_factory: Callable[..., FastAPI]) -> AsyncIterator[AsyncClient]:
    """Yield an AsyncClient against a healthy default test app."""
    app = app_factory()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as async_client:
        yield async_client
