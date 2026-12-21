"""TrustedHost ASGI wrapper returning normalized JSON errors."""

from __future__ import annotations

from collections.abc import Sequence

from starlette import status
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import build_error_response
from app.core.request_context import get_request_id


class NormalizedTrustedHostMiddleware:
    """Delegates host validation to TrustedHostMiddleware and normalizes 400 responses."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        allowed_hosts: Sequence[str] | None = None,
        www_redirect: bool = True,
    ) -> None:
        self.app = app
        self.allowed_hosts = allowed_hosts
        self.www_redirect = www_redirect

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        inner_reached = False
        suppress_plain_400 = False

        async def inner_app(inner_scope: Scope, inner_receive: Receive, inner_send: Send) -> None:
            nonlocal inner_reached
            inner_reached = True
            await self.app(inner_scope, inner_receive, inner_send)

        async def send_wrapper(message: Message) -> None:
            nonlocal suppress_plain_400
            if not inner_reached:
                if (
                    message["type"] == "http.response.start"
                    and message.get("status") == status.HTTP_400_BAD_REQUEST
                ):
                    suppress_plain_400 = True
                    return
                if suppress_plain_400 and message["type"] == "http.response.body":
                    if not message.get("more_body", False):
                        response = build_error_response(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            code="invalid_host_header",
                            message="Invalid host header.",
                            request_id=self._get_request_id(scope),
                        )
                        await response(scope, receive, send)
                    return

            await send(message)

        validator = TrustedHostMiddleware(
            inner_app,
            allowed_hosts=self.allowed_hosts,
            www_redirect=self.www_redirect,
        )
        await validator(scope, receive, send_wrapper)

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
