"""Application configuration via Pydantic Settings."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Annotated, Any, Literal
from urllib.parse import urlparse

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

AppEnv = Literal["development", "test", "staging", "production"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

_PLACEHOLDER_MARKERS = ("REPLACE_WITH", "CHANGE_ME")


def _parse_str_list(value: Any) -> list[str]:
    """Parse a JSON array, comma-separated string, or list into trimmed strings."""
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return []
        if stripped.startswith("["):
            parsed = json.loads(stripped)
            if not isinstance(parsed, list):
                raise ValueError("Expected a JSON list of strings.")
            return [str(item).strip() for item in parsed if str(item).strip()]
        return [item.strip() for item in stripped.split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    raise ValueError("Expected a comma-separated string or list of strings.")


def _is_placeholder(secret_value: str) -> bool:
    upper = secret_value.upper()
    return any(marker in upper for marker in _PLACEHOLDER_MARKERS)


class Settings(BaseSettings):
    """Typed runtime configuration loaded from environment variables and optional .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: AppEnv = "development"
    log_level: LogLevel = "INFO"

    database_url: SecretStr = Field(
        default=SecretStr("postgresql+asyncpg://inferflow@127.0.0.1:5432/inferflow"),
    )
    redis_url: SecretStr = Field(
        default=SecretStr("redis://127.0.0.1:6379/0"),
    )

    app_secret_key: SecretStr = Field(default=SecretStr(""))
    provider_encryption_key: SecretStr = Field(default=SecretStr(""))
    provider_encryption_key_version: str = Field(default="v1", min_length=1, max_length=64)

    frontend_origin: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"],
    )
    allowed_hosts: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["localhost", "127.0.0.1"],
    )

    max_request_body_bytes: int = Field(default=1_048_576, gt=0)
    health_check_timeout_seconds: float = Field(default=2.0, gt=0.0, le=30.0)

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw:
            raise ValueError("DATABASE_URL must not be empty.")
        parsed = urlparse(raw)
        if parsed.scheme not in {"postgresql+asyncpg", "postgresql", "postgres"}:
            raise ValueError(
                "DATABASE_URL must use a PostgreSQL scheme "
                "(postgresql+asyncpg, postgresql, or postgres)."
            )
        if not parsed.hostname:
            raise ValueError("DATABASE_URL must include a hostname.")
        return SecretStr(raw)

    @field_validator("redis_url")
    @classmethod
    def _validate_redis_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw:
            raise ValueError("REDIS_URL must not be empty.")
        parsed = urlparse(raw)
        if parsed.scheme not in {"redis", "rediss"}:
            raise ValueError("REDIS_URL must use redis:// or rediss://.")
        if not parsed.hostname:
            raise ValueError("REDIS_URL must include a hostname.")
        return SecretStr(raw)

    @field_validator("frontend_origin", mode="before")
    @classmethod
    def _validate_frontend_origin(cls, value: Any) -> list[str]:
        origins = _parse_str_list(value)
        if not origins:
            raise ValueError("FRONTEND_ORIGIN must include at least one explicit origin.")
        normalized: list[str] = []
        for origin in origins:
            if origin == "*" or "*" in origin:
                raise ValueError("FRONTEND_ORIGIN must not contain wildcards (*).")
            cleaned = origin.rstrip("/")
            parsed = urlparse(cleaned)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"Invalid origin in FRONTEND_ORIGIN: {origin}")
            if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
                raise ValueError(f"Origin must not include path, query, or fragment: {origin}")
            normalized.append(cleaned)
        return normalized

    @field_validator("allowed_hosts", mode="before")
    @classmethod
    def _validate_allowed_hosts(cls, value: Any) -> list[str]:
        hosts = _parse_str_list(value)
        if not hosts:
            raise ValueError("ALLOWED_HOSTS must include at least one host.")
        for host in hosts:
            if host == "*":
                raise ValueError("ALLOWED_HOSTS must not contain wildcard '*'.")
        return hosts

    @model_validator(mode="after")
    def _validate_non_dev_secrets(self) -> Settings:
        if self.app_env in {"staging", "production"}:
            app_secret = self.app_secret_key.get_secret_value().strip()
            if len(app_secret) < 16 or _is_placeholder(app_secret):
                raise ValueError(
                    "APP_SECRET_KEY must be set to a strong non-placeholder value "
                    "in staging/production."
                )
            enc_key = self.provider_encryption_key.get_secret_value().strip()
            if not enc_key or _is_placeholder(enc_key):
                raise ValueError(
                    "PROVIDER_ENCRYPTION_KEY must be set to a non-placeholder value "
                    "in staging/production."
                )
            db_url = self.database_url.get_secret_value()
            if _is_placeholder(db_url):
                raise ValueError("DATABASE_URL must not contain placeholder credentials.")
        return self

    def effective_allowed_hosts(self) -> list[str]:
        """Return configured trusted hosts (including testserver in test environment)."""
        hosts = list(self.allowed_hosts)
        if self.app_env == "test" and "testserver" not in hosts:
            hosts.append("testserver")
        return hosts


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
