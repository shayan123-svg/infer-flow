"""Normalized JSON error responses and FastAPI exception handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import redact_text
from app.core.request_context import REQUEST_ID_HEADER, get_request_id, request_id_ctx

logger = logging.getLogger(__name__)

_STATUS_CODE_MAP: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "bad_request",
    status.HTTP_401_UNAUTHORIZED: "unauthorized",
    status.HTTP_403_FORBIDDEN: "forbidden",
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
    status.HTTP_409_CONFLICT: "conflict",
    status.HTTP_413_CONTENT_TOO_LARGE: "request_too_large",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "validation_error",
    status.HTTP_429_TOO_MANY_REQUESTS: "rate_limit_exceeded",
    status.HTTP_503_SERVICE_UNAVAILABLE: "service_unavailable",
}


def resolve_request_id(request: Request | None = None) -> str:
    """Return the active correlation ID from context or request state."""
    ctx_id = get_request_id()
    if ctx_id:
        return ctx_id
    if request is not None:
        state_id = getattr(request.state, "request_id", None)
        if isinstance(state_id, str) and state_id:
            return state_id
    return ""


class InferFlowError(Exception):
    """Domain exception rendered into the normalized InferFlow JSON error envelope."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        retryable: bool | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.retryable = retryable
        self.headers = headers


def build_error_payload(
    *,
    code: str,
    message: str,
    request_id: str,
    retryable: bool | None = None,
) -> dict[str, Any]:
    """Build the normalized error envelope without leaking sensitive data."""
    error: dict[str, Any] = {
        "code": code,
        "message": redact_text(message),
        "request_id": request_id,
    }
    if retryable is not None:
        error["retryable"] = retryable
    return {"error": error}


def build_error_response(
    *,
    status_code: int,
    code: str,
    message: str,
    request_id: str,
    retryable: bool | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Create a JSONResponse with normalized error schema and X-Request-ID header."""
    merged_headers = dict(headers) if headers else {}
    if request_id:
        merged_headers.setdefault(REQUEST_ID_HEADER, request_id)
    return JSONResponse(
        status_code=status_code,
        content=build_error_payload(
            code=code,
            message=message,
            request_id=request_id,
            retryable=retryable,
        ),
        headers=merged_headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register normalized JSON handlers for domain, HTTP, validation, and unhandled errors."""

    @app.exception_handler(InferFlowError)
    async def inferflow_exception_handler(
        request: Request,
        exc: InferFlowError,
    ) -> JSONResponse:
        request_id = resolve_request_id(request)
        return build_error_response(
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            request_id=request_id,
            retryable=exc.retryable,
            headers=exc.headers,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        request_id = resolve_request_id(request)
        code = _STATUS_CODE_MAP.get(
            exc.status_code,
            "internal_server_error" if exc.status_code >= 500 else "http_error",
        )
        if exc.status_code >= 500:
            message = (
                "Service temporarily unavailable."
                if exc.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
                else "An internal server error occurred."
            )
        elif isinstance(exc.detail, str) and exc.detail.strip():
            message = exc.detail
        else:
            message = "Request could not be processed."

        safe_headers = dict(exc.headers) if exc.headers else None
        return build_error_response(
            status_code=exc.status_code,
            code=code,
            message=message,
            request_id=request_id,
            headers=safe_headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        request_id = resolve_request_id(request)
        parts: list[str] = []
        for err in exc.errors():
            loc = ".".join(str(segment) for segment in err.get("loc", ()))
            msg = str(err.get("msg", "Invalid value"))
            parts.append(f"{loc}: {msg}" if loc else msg)
        summary = "; ".join(parts) if parts else "Request validation failed."
        return build_error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="validation_error",
            message=summary,
            request_id=request_id,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        request_id = resolve_request_id(request)
        token = request_id_ctx.set(request_id) if request_id and get_request_id() is None else None
        try:
            logger.exception(
                "Unhandled exception during request processing",
                extra={
                    "error_type": type(exc).__name__,
                    "request_id": request_id or None,
                },
            )
        finally:
            if token is not None:
                request_id_ctx.reset(token)
        return build_error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="internal_server_error",
            message="An internal server error occurred.",
            request_id=request_id,
        )
