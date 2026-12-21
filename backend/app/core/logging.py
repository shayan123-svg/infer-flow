"""Structured JSON logging with secret and DSN redaction."""

from __future__ import annotations

import json
import logging
import re
import sys
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from pydantic import SecretStr

from app.core.request_context import get_request_id

REDACTED = "[REDACTED]"

_SENSITIVE_KEY_TOKENS = (
    "authorization",
    "proxy_authorization",
    "api_key",
    "apikey",
    "password",
    "passwd",
    "secret",
    "token",
    "dsn",
    "database_url",
    "redis_url",
    "cookie",
    "credential",
    "private_key",
    "encryption_key",
    "session_id",
)

_URL_USERINFO_RE = re.compile(
    r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^\s:@/]+):([^\s@/]+)@",
)
_URL_PASS_ONLY_RE = re.compile(
    r"([a-zA-Z][a-zA-Z0-9+.-]*://):([^\s@/]+)@",
)
_AUTH_SCHEME_RE = re.compile(
    r"\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]+",
    re.IGNORECASE,
)
_SENSITIVE_KEY_PATTERN = (
    r"(?:authorization|proxy[-_]?authorization|api[-_]?key|x-api-key|password|passwd|"
    r"secret|app_secret_key|provider_encryption_key|encryption_key|private_key|"
    r"token|access_token|refresh_token|id_token|dsn|database_url|redis_url|"
    r"cookie|set-cookie|credential|credentials|session_id)"
)
_KEY_VALUE_SECRET_RE = re.compile(
    rf"""(?P<kquote>["']?)\b(?P<key>(?:[a-z0-9_-]+[_-])?{_SENSITIVE_KEY_PATTERN})\b(?P=kquote)"""
    r"""(?P<sep>\s*[=:]\s*)"""
    r"""(?:(?P<vquote>["'])(?P<qval>(?:\\.|(?!(?P=vquote)).)*)(?P=vquote)|(?P<uval>[^\s,;'"}\]]+))""",
    re.IGNORECASE,
)
_KNOWN_TOKEN_PREFIX_RE = re.compile(
    r"\b(sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9]{10,}|"
    r"AIza[0-9A-Za-z_-]{16,}|xox[baprs]-[A-Za-z0-9-]{10,})",
)

_STANDARD_RECORD_ATTRS = frozenset(logging.makeLogRecord({}).__dict__.keys()) | {
    "message",
    "asctime",
}


def _replace_key_value_secret(match: re.Match[str]) -> str:
    kquote = match.group("kquote")
    key = match.group("key")
    sep = match.group("sep")
    vquote = match.group("vquote")
    if vquote is not None:
        return f"{kquote}{key}{kquote}{sep}{vquote}{REDACTED}{vquote}"
    return f"{kquote}{key}{kquote}{sep}{REDACTED}"


def is_sensitive_key(key: str) -> bool:
    """Return True if a field or header name may hold credentials or secrets."""
    normalized = key.strip().lower().replace("-", "_")
    return any(token in normalized for token in _SENSITIVE_KEY_TOKENS)


def redact_text(text: str) -> str:
    """Redact credential URLs, auth headers, token prefixes, and key-value secrets."""
    redacted = _URL_USERINFO_RE.sub(rf"\1{REDACTED}:{REDACTED}@", text)
    redacted = _URL_PASS_ONLY_RE.sub(rf"\1:{REDACTED}@", redacted)
    redacted = _AUTH_SCHEME_RE.sub(rf"\1 {REDACTED}", redacted)
    redacted = _KEY_VALUE_SECRET_RE.sub(_replace_key_value_secret, redacted)
    redacted = _KNOWN_TOKEN_PREFIX_RE.sub(REDACTED, redacted)
    return redacted


def redact_value(value: Any, *, key_hint: str | None = None) -> Any:
    """Recursively redact sensitive keys, SecretStr values, and secret patterns."""
    if key_hint is not None and is_sensitive_key(key_hint):
        return None if value is None else REDACTED
    if isinstance(value, SecretStr):
        return REDACTED
    if isinstance(value, Mapping):
        return {str(k): redact_value(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [redact_value(item) for item in value]
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    return redact_text(str(value))


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON with redaction and request_id."""

    def __init__(
        self,
        *,
        service_name: str = "inferflow-backend",
        environment: str = "development",
    ) -> None:
        super().__init__()
        self.service_name = service_name
        self.environment = environment

    def format(self, record: logging.LogRecord) -> str:
        timestamp = (
            datetime.fromtimestamp(record.created, tz=UTC).isoformat().replace("+00:00", "Z")
        )
        request_id = getattr(record, "request_id", None) or get_request_id()

        payload: dict[str, Any] = {
            "timestamp": timestamp,
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "request_id": request_id,
            "service": self.service_name,
            "environment": self.environment,
        }

        for key, value in record.__dict__.items():
            if key in _STANDARD_RECORD_ATTRS or key in payload or key.startswith("_"):
                continue
            payload[key] = redact_value(value, key_hint=key)

        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))

        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_logging(*, log_level: str = "INFO", environment: str = "development") -> None:
    """Configure root logging to emit structured JSON logs to stdout."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter(environment=environment))

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(log_level.upper())

    for noisy_logger in ("uvicorn.access",):
        logging.getLogger(noisy_logger).handlers.clear()
        logging.getLogger(noisy_logger).propagate = True
