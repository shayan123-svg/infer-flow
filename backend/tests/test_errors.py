"""Tests for normalized JSON error handlers."""

from __future__ import annotations

import io
import json
import logging
from collections.abc import Callable

from fastapi import FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.logging import REDACTED, JsonLogFormatter


async def test_404_returns_normalized_error_with_request_id(client: AsyncClient) -> None:
    response = await client.get(
        "/non-existent-route",
        headers={"X-Request-ID": "req-404-check"},
    )
    assert response.status_code == 404
    assert response.headers["X-Request-ID"] == "req-404-check"
    assert response.json() == {
        "error": {
            "code": "not_found",
            "message": "Not Found",
            "request_id": "req-404-check",
        }
    }


async def test_validation_error_returns_422_without_echoing_secret_values(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()

    class Item(BaseModel):
        count: int
        api_key: str

    @app.post("/_test/validate")
    async def _validate(item: Item) -> dict[str, int]:
        return {"count": item.count}

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.post(
            "/_test/validate",
            json={"count": "not-an-int", "api_key": "sk-very-secret-token-value"},
        )

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["request_id"]
    assert "sk-very-secret-token-value" not in response.text


async def test_http_500_exception_hides_internal_detail(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()

    @app.get("/_test/http-500")
    async def _http_500() -> None:
        raise HTTPException(
            status_code=500,
            detail="postgresql+asyncpg://user:secretpass@db.internal:5432/prod crashed",
        )

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/_test/http-500")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "internal_server_error"
    assert body["error"]["message"] == "An internal server error occurred."
    assert "secretpass" not in response.text
    assert "db.internal" not in response.text


async def test_unhandled_exception_returns_500_without_traceback_or_secret_leak(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()

    @app.get("/_test/crash")
    async def _crash() -> None:
        raise RuntimeError(
            "Crash with Bearer my-secret-jwt, "
            'password="hunter2", {"password":"json-password"}, '
            "and postgresql+asyncpg://u:p@host:5432/db"
        )

    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonLogFormatter(environment="test"))
    err_logger = logging.getLogger("app.core.errors")
    err_logger.addHandler(handler)
    err_logger.setLevel(logging.ERROR)

    try:
        async with AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False),
            base_url="http://localhost",
        ) as ac:
            response = await ac.get(
                "/_test/crash",
                headers={"X-Request-ID": "req-crash-1"},
            )
    finally:
        err_logger.removeHandler(handler)

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "req-crash-1"
    body = response.json()
    assert body == {
        "error": {
            "code": "internal_server_error",
            "message": "An internal server error occurred.",
            "request_id": "req-crash-1",
        }
    }
    assert "Traceback" not in response.text
    assert "RuntimeError" not in response.text
    assert "my-secret-jwt" not in response.text

    log_lines = [line for line in stream.getvalue().splitlines() if line.strip()]
    assert len(log_lines) == 1
    log_entry = json.loads(log_lines[0])
    assert log_entry["request_id"] == "req-crash-1"
    assert log_entry["level"] == "ERROR"
    assert log_entry["error_type"] == "RuntimeError"
    assert "hunter2" not in log_entry["exception"]
    assert "json-password" not in log_entry["exception"]
    assert "my-secret-jwt" not in log_entry["exception"]
    assert REDACTED in log_entry["exception"]
