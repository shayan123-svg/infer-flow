"""Correlation and request ID context utilities."""

from __future__ import annotations

import re
import uuid
from contextvars import ContextVar

REQUEST_ID_HEADER = "X-Request-ID"
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)


def normalize_request_id(candidate: str | None) -> str:
    """Validate an incoming request ID or generate a fresh UUID4."""
    if candidate is not None:
        cleaned = candidate.strip()
        if _REQUEST_ID_PATTERN.fullmatch(cleaned):
            return cleaned
    return str(uuid.uuid4())


def get_request_id() -> str | None:
    """Return the active request ID from context, if present."""
    return request_id_ctx.get()
