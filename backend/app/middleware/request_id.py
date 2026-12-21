"""Correlation / request ID ASGI middleware."""

from __future__ import annotations

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.request_context import (
    REQUEST_ID_HEADER,
    normalize_request_id,
    request_id_ctx,
)


class RequestIDMiddleware:
    """Assigns or validates X-Request-ID and propagates it via contextvar and headers."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        raw_request_id: str | None = None
        for header_name, header_value in scope.get("headers", ()):
            if header_name.lower() == b"x-request-id":
                raw_request_id = header_value.decode("latin-1", errors="ignore")
                break

        request_id = normalize_request_id(raw_request_id)
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_ctx.set(request_id)

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)
        finally:
            request_id_ctx.reset(token)
