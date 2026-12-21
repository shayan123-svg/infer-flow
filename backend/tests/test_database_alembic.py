"""Tests for SQLAlchemy 2 async helpers and Alembic baseline configuration."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.base import Base
from app.database.session import create_db_engine, normalize_async_database_url
from app.main import create_app


def test_normalize_async_database_url_preserves_ssl_and_converts_scheme() -> None:
    raw = "postgresql://user:pass@db.supabase.co:5432/postgres?ssl=require"
    normalized = normalize_async_database_url(raw)
    assert normalized == "postgresql+asyncpg://user:pass@db.supabase.co:5432/postgres?ssl=require"

    already_async = "postgresql+asyncpg://user:pass@127.0.0.1:5432/inferflow"
    assert normalize_async_database_url(already_async) == already_async


async def test_create_db_engine_and_dispose() -> None:
    engine = create_db_engine("postgresql+asyncpg://inferflow:pass@127.0.0.1:5432/inferflow")
    assert engine.url.drivername == "postgresql+asyncpg"
    await engine.dispose()


def test_alembic_ini_has_no_hardcoded_credentials() -> None:
    alembic_ini = Path(__file__).resolve().parent.parent / "alembic.ini"
    content = alembic_ini.read_text(encoding="utf-8")
    assert "postgresql" not in content
    assert "password" not in content.lower()
    assert Base.metadata is not None


def test_lifespan_initializes_and_disposes_db_and_redis(test_settings: Settings) -> None:
    mock_engine = AsyncMock()
    mock_engine.dispose = AsyncMock()
    mock_redis = AsyncMock()
    mock_redis.aclose = AsyncMock()

    with (
        patch("app.main.create_db_engine", return_value=mock_engine) as create_engine_mock,
        patch("app.main.create_redis_client", return_value=mock_redis) as create_redis_mock,
    ):
        app = create_app(settings=test_settings)
        with TestClient(app, base_url="http://localhost") as tc:
            resp = tc.get("/health/live")
            assert resp.status_code == 200
            create_engine_mock.assert_called_once()
            create_redis_mock.assert_called_once()
            assert app.state.db_engine is mock_engine
            assert app.state.redis_client is mock_redis

        mock_redis.aclose.assert_awaited_once()
        mock_engine.dispose.assert_awaited_once()
