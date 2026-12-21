"""Request body size limit ASGI middleware."""

from __future__ import annotations

from starlette import status
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import build_error_response
from app.core.request_context import get_request_id


class _BodyTooLargeError(Exception):
    """Internal signal raised when streamed request body exceeds max_bytes."""


class BodySizeLimitMiddleware:
    """Rejects requests whose Content-Length or streamed body exceeds max_bytes."""

    def __init__(self, app: ASGIApp, *, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = self._get_request_id(scope)

        for header_name, header_value in scope.get("headers", ()):
            if header_name.lower() == b"content-length":
                raw_len = header_value.decode("latin-1", errors="ignore").strip()
                try:
                    content_length = int(raw_len)
                except ValueError:
                    response = build_error_response(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="invalid_content_length",
                        message="Invalid Content-Length header.",
                        request_id=request_id,
                    )
                    await response(scope, receive, send)
                    return

                if content_length < 0:
                    response = build_error_response(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        code="invalid_content_length",
                        message="Invalid Content-Length header.",
                        request_id=request_id,
                    )
                    await response(scope, receive, send)
                    return

                if content_length > self.max_bytes:
                    response = build_error_response(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        code="request_too_large",
                        message="Request body exceeds the configured maximum size.",
                        request_id=request_id,
                    )
                    await response(scope, receive, send)
                    return
                break

        received_bytes = 0
        response_started = False

        async def limited_receive() -> Message:
            nonlocal received_bytes
            message = await receive()
            if message["type"] == "http.request":
                body = message.get("body", b"")
                received_bytes += len(body)
                if received_bytes > self.max_bytes:
                    raise _BodyTooLargeError
            return message

        async def tracked_send(message: Message) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLargeError:
            if not response_started:
                response = build_error_response(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    code="request_too_large",
                    message="Request body exceeds the configured maximum size.",
                    request_id=request_id,
                )
                await response(scope, receive, send)

    @staticmethod
    def _get_request_id(scope: Scope) -> str:
        ctx_id = get_request_id()
        if ctx_id:
            return ctx_id
        state = scope.get("state")
        if isinstance(state, dict):
            state_id = state.get("request_id")
            if isinstance(state_id, str):
                return state_id
        return ""
