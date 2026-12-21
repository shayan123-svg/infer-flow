"""Tests for Pydantic Settings validation, TrustedHost, and CORS allowlist."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr, ValidationError

from app.core.config import Settings


def test_settings_accept_comma_separated_and_single_origins() -> None:
    s1 = Settings(frontend_origin="http://localhost:3000/")  # type: ignore[arg-type]
    assert s1.frontend_origin == ["http://localhost:3000"]

    s2 = Settings(
        frontend_origin="http://localhost:3000, https://app.example.com",  # type: ignore[arg-type]
        allowed_hosts="localhost,api.example.com",  # type: ignore[arg-type]
    )
    assert s2.frontend_origin == ["http://localhost:3000", "https://app.example.com"]
    assert s2.allowed_hosts == ["localhost", "api.example.com"]


def test_settings_reject_wildcard_cors_and_invalid_origins() -> None:
    with pytest.raises(ValidationError):
        Settings(frontend_origin=["*"])

    with pytest.raises(ValidationError):
        Settings(frontend_origin=["https://*.example.com"])

    with pytest.raises(ValidationError):
        Settings(frontend_origin=["ftp://localhost:3000"])

    with pytest.raises(ValidationError):
        Settings(allowed_hosts=["*"])


def test_settings_require_non_placeholder_secrets_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(
            app_env="production",
            app_secret_key=SecretStr("REPLACE_WITH_RANDOM_SECRET"),
            provider_encryption_key=SecretStr("valid-key"),
        )

    with pytest.raises(ValidationError):
        Settings(
            app_env="staging",
            app_secret_key=SecretStr("strong-production-secret-value-123"),
            provider_encryption_key=SecretStr(""),
        )

    prod_settings = Settings(
        app_env="production",
        database_url=SecretStr(
            "postgresql+asyncpg://user:realpass@db.example.com:5432/inferflow?ssl=require"
        ),
        app_secret_key=SecretStr("strong-production-secret-value-123"),
        provider_encryption_key=SecretStr("base64-encoded-32-byte-production-key"),
    )
    assert prod_settings.app_env == "production"
    assert "testserver" not in prod_settings.effective_allowed_hosts()


async def test_cors_allows_configured_origin_and_blocks_unknown_origin(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        allowed_resp = await ac.get(
            "/health/live",
            headers={"Origin": "http://localhost:3000"},
        )
        assert allowed_resp.status_code == 200
        assert allowed_resp.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert allowed_resp.headers.get("access-control-allow-credentials") == "true"

        disallowed_resp = await ac.get(
            "/health/live",
            headers={"Origin": "https://evil.example.com"},
        )
        assert disallowed_resp.status_code == 200
        assert "access-control-allow-origin" not in disallowed_resp.headers


async def test_trusted_host_rejects_unlisted_host_header(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://evil.example.com",
    ) as ac:
        response = await ac.get(
            "/health/live",
            headers={"X-Request-ID": "req-bad-host-1"},
        )

    assert response.status_code == 400
    assert response.headers["X-Request-ID"] == "req-bad-host-1"
    assert response.json() == {
        "error": {
            "code": "invalid_host_header",
            "message": "Invalid host header.",
            "request_id": "req-bad-host-1",
        }
    }
