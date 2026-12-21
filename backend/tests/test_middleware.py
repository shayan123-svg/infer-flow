"""Tests for correlation ID middleware and request body size limits."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable

from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient

from app.core.request_context import get_request_id


async def test_request_id_generated_when_missing(client: AsyncClient) -> None:
    response = await client.get("/health/live")
    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]
    parsed = uuid.UUID(request_id)
    assert parsed.version == 4
    assert response.json()["request_id"] == request_id


async def test_valid_request_id_is_propagated_to_context_and_response(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()
    observed_ctx_ids: list[str | None] = []

    @app.get("/_test/ctx")
    async def _ctx_route(request: Request) -> dict[str, str | None]:
        observed_ctx_ids.append(get_request_id())
        return {
            "ctx_id": get_request_id(),
            "state_id": request.state.request_id,
        }

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.get("/_test/ctx", headers={"X-Request-ID": "req_abc-123.45"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req_abc-123.45"
    assert response.json() == {
        "ctx_id": "req_abc-123.45",
        "state_id": "req_abc-123.45",
    }
    assert observed_ctx_ids == ["req_abc-123.45"]
    assert get_request_id() is None


async def test_invalid_request_id_header_is_sanitized_with_uuid4(
    client: AsyncClient,
) -> None:
    bad_ids = [
        "bad id with spaces",
        "bad;injection=1",
        "a" * 129,
        "   ",
        "../etc/passwd",
    ]
    for bad_id in bad_ids:
        response = await client.get("/health/live", headers={"X-Request-ID": bad_id})
        assert response.status_code == 200
        returned_id = response.headers["X-Request-ID"]
        assert returned_id != bad_id
        assert uuid.UUID(returned_id).version == 4


async def test_body_size_limit_rejects_large_content_length_with_413(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()

    @app.post("/_test/echo")
    async def _echo(request: Request) -> dict[str, int]:
        body = await request.body()
        return {"size": len(body)}

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        ok_resp = await ac.post("/_test/echo", content=b"x" * 1024)
        assert ok_resp.status_code == 200
        assert ok_resp.json()["size"] == 1024

        large_resp = await ac.post("/_test/echo", content=b"x" * 1025)
        assert large_resp.status_code == 413
        body = large_resp.json()
        assert body["error"]["code"] == "request_too_large"
        assert body["error"]["request_id"] == large_resp.headers["X-Request-ID"]


async def test_body_size_limit_rejects_oversized_chunked_stream_with_413(
    app_factory: Callable[..., FastAPI],
) -> None:
    app = app_factory()

    @app.post("/_test/stream-echo")
    async def _stream_echo(request: Request) -> dict[str, int]:
        body = await request.body()
        return {"size": len(body)}

    async def _chunks() -> AsyncIterator[bytes]:
        yield b"a" * 600
        yield b"b" * 600

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        response = await ac.post("/_test/stream-echo", content=_chunks())

    assert response.status_code == 413
    payload = response.json()
    assert payload["error"]["code"] == "request_too_large"
    assert payload["error"]["request_id"]
