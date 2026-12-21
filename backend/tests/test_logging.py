"""Tests for structured JSON logging and secret/DSN redaction."""

from __future__ import annotations

import json
import logging

from pydantic import SecretStr

from app.core.logging import REDACTED, JsonLogFormatter, redact_text, redact_value
from app.core.request_context import request_id_ctx


def test_json_log_formatter_includes_required_fields_and_redacts_secrets() -> None:
    formatter = JsonLogFormatter(environment="test")
    token = request_id_ctx.set("req-log-123")
    try:
        record = logging.LogRecord(
            name="inferflow.test",
            level=logging.INFO,
            pathname=__file__,
            lineno=10,
            msg=(
                "Connecting to postgresql+asyncpg://inferflow:mysecret@db.host:5432/app "
                "with Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig and api_key=sk-1234567890abcdef"
            ),
            args=(),
            exc_info=None,
        )
        record.authorization = "Bearer top-secret-token"
        record.headers = {
            "Authorization": "Bearer secret-header-jwt",
            "X-API-Key": "my-api-key-value",
            "Cookie": "session=abc123",
            "X-Request-ID": "req-log-123",
        }
        record.dsn = SecretStr("redis://:redispass@redis.host:6379/0")

        output = formatter.format(record)
        parsed = json.loads(output)

        assert parsed["timestamp"].endswith("Z")
        assert parsed["level"] == "INFO"
        assert parsed["logger"] == "inferflow.test"
        assert parsed["request_id"] == "req-log-123"
        assert parsed["environment"] == "test"

        assert "mysecret" not in parsed["message"]
        assert "eyJhbGciOiJIUzI1NiJ9" not in parsed["message"]
        assert "sk-1234567890abcdef" not in parsed["message"]
        assert parsed["authorization"] == REDACTED
        assert parsed["dsn"] == REDACTED
        assert parsed["headers"]["Authorization"] == REDACTED
        assert parsed["headers"]["X-API-Key"] == REDACTED
        assert parsed["headers"]["Cookie"] == REDACTED
        assert parsed["headers"]["X-Request-ID"] == "req-log-123"
    finally:
        request_id_ctx.reset(token)


def test_json_log_formatter_redacts_exception_tracebacks() -> None:
    formatter = JsonLogFormatter(environment="test")
    try:
        raise RuntimeError(
            "Failed DSN postgresql+asyncpg://admin:verysecretpass@10.0.0.5:5432/prod "
            'with password="hunter2" and payload={"api_key":"top-secret-key","secret":"s3cr3t"}'
        )
    except RuntimeError as exc:
        record = logging.LogRecord(
            name="inferflow.error",
            level=logging.ERROR,
            pathname=__file__,
            lineno=50,
            msg="Unhandled failure",
            args=(),
            exc_info=(type(exc), exc, exc.__traceback__),
        )
        output = formatter.format(record)
        parsed = json.loads(output)
        assert "verysecretpass" not in parsed["exception"]
        assert "hunter2" not in parsed["exception"]
        assert "top-secret-key" not in parsed["exception"]
        assert "s3cr3t" not in parsed["exception"]
        assert REDACTED in parsed["exception"]


def test_redact_helpers_cover_common_patterns() -> None:
    text = (
        "redis://:pass123@localhost:6379/0 "
        "token=ghp_1234567890abcdefghij "
        "Basic dXNlcjpwYXNz "
        "secret: supersecret"
    )
    cleaned = redact_text(text)
    assert "pass123" not in cleaned
    assert "ghp_1234567890abcdefghij" not in cleaned
    assert "dXNlcjpwYXNz" not in cleaned
    assert "supersecret" not in cleaned

    nested = redact_value({"nested": {"password": "pw", "safe": "ok"}})
    assert nested == {"nested": {"password": REDACTED, "safe": "ok"}}


def test_redact_text_handles_quoted_and_json_secrets() -> None:
    payload = (
        'password="hunter2" '
        "db_password='quoted secret with spaces' "
        '{"password":"json-hunter2","token":"tok-val","api_key":"key-val","user":"alice"} '
        "{'secret': 'single-quoted-secret', 'authorization': 'Bearer abc123'} "
        'client_secret="escaped\\"quote\\"secret" '
        'tokenizer="cl100k_base"'
    )
    cleaned = redact_text(payload)

    for leaked in (
        "hunter2",
        "quoted secret with spaces",
        "json-hunter2",
        "tok-val",
        "key-val",
        "single-quoted-secret",
        "abc123",
        "escaped",
    ):
        assert leaked not in cleaned

    assert 'password="[REDACTED]"' in cleaned
    assert "db_password='[REDACTED]'" in cleaned
    assert '"password":"[REDACTED]"' in cleaned
    assert '"token":"[REDACTED]"' in cleaned
    assert '"api_key":"[REDACTED]"' in cleaned
    assert '"user":"alice"' in cleaned
    assert "'secret': '[REDACTED]'" in cleaned
    assert 'tokenizer="cl100k_base"' in cleaned
