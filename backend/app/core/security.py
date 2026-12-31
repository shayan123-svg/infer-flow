"""Cryptographic, identity, credential encryption, and SSRF protection primitives."""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.core.config import Settings

_PASSWORD_HASHER = PasswordHasher()
_API_KEY_PREFIX = "ifk_"
_JWT_ISSUER = "inferflow"
_NONCE_SIZE = 12
_AES_KEY_SIZE = 32
_BLOCKED_METADATA_HOSTS = frozenset(
    {
        "metadata.google.internal",
        "metadata.goog",
        "169.254.169.254",
        "100.100.100.200",
    }
)


class SecurityConfigError(ValueError):
    """Raised when required cryptographic configuration is missing or invalid."""


class DecryptionError(ValueError):
    """Raised when encrypted provider credentials cannot be decrypted or authenticated."""


class TokenError(ValueError):
    """Raised when a session JWT is missing, malformed, expired, or invalid."""


class UnsafeURLError(ValueError):
    """Raised when an outbound URL fails SSRF validation."""


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password:
        raise ValueError("Password must not be empty.")
    return _PASSWORD_HASHER.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash in constant time."""
    if not password or not password_hash:
        return False
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if stored Argon2id hash parameters should be upgraded."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


@dataclass(frozen=True)
class AccessTokenClaims:
    """Validated claims extracted from a dashboard session JWT."""

    user_id: uuid.UUID
    organization_id: uuid.UUID
    role: str
    token_id: str
    expires_at: datetime


def create_access_token(
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
    role: str,
    secret: str,
    expires_minutes: int = 60,
    algorithm: str = "HS256",
) -> tuple[str, datetime]:
    """Sign a short-lived dashboard session JWT."""
    if len(secret.strip()) < 16:
        raise SecurityConfigError(
            "APP_SECRET_KEY must be at least 16 characters to issue session tokens."
        )
    now = datetime.now(tz=UTC)
    expires_at = now + timedelta(minutes=expires_minutes)
    payload: dict[str, Any] = {
        "iss": _JWT_ISSUER,
        "sub": str(user_id),
        "org_id": str(organization_id),
        "role": role,
        "typ": "access",
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": secrets.token_hex(16),
    }
    token = jwt.encode(payload, secret, algorithm=algorithm)
    return token, expires_at


def decode_access_token(
    token: str,
    *,
    secret: str,
    algorithm: str = "HS256",
) -> AccessTokenClaims:
    """Decode and strictly validate a dashboard session JWT."""
    if len(secret.strip()) < 16:
        raise SecurityConfigError("APP_SECRET_KEY must be at least 16 characters.")
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[algorithm],
            issuer=_JWT_ISSUER,
            options={"require": ["iss", "sub", "org_id", "role", "typ", "exp", "iat", "jti"]},
        )
    except jwt.PyJWTError as exc:
        raise TokenError("Invalid or expired session token.") from exc

    if payload.get("typ") != "access":
        raise TokenError("Unexpected token type.")

    try:
        user_id = uuid.UUID(str(payload["sub"]))
        org_id = uuid.UUID(str(payload["org_id"]))
        expires_at = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
    except (ValueError, TypeError, KeyError) as exc:
        raise TokenError("Malformed session token claims.") from exc

    role = payload.get("role")
    jti = payload.get("jti")
    if not isinstance(role, str) or not role or not isinstance(jti, str) or not jti:
        raise TokenError("Malformed session token claims.")

    return AccessTokenClaims(
        user_id=user_id,
        organization_id=org_id,
        role=role,
        token_id=jti,
        expires_at=expires_at,
    )


def hash_api_key(plaintext_key: str, *, pepper: str) -> str:
    """Hash a client API key with HMAC-SHA256 using the server-side pepper."""
    if not pepper:
        raise SecurityConfigError("API_KEY_PEPPER or APP_SECRET_KEY must be configured.")
    return hmac.new(
        pepper.encode("utf-8"),
        plaintext_key.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def extract_api_key_prefix(plaintext_key: str) -> str:
    """Return the non-secret lookup prefix for a generated InferFlow API key."""
    return plaintext_key[:12]


def generate_api_key(*, pepper: str) -> tuple[str, str, str]:
    """Generate a high-entropy InferFlow API key returning (plaintext, prefix, hash)."""
    random_part = secrets.token_urlsafe(32)
    plaintext = f"{_API_KEY_PREFIX}{random_part}"
    prefix = extract_api_key_prefix(plaintext)
    key_hash = hash_api_key(plaintext, pepper=pepper)
    return plaintext, prefix, key_hash


def verify_api_key(plaintext_key: str, stored_hash: str, *, pepper: str) -> bool:
    """Verify an API key against its stored HMAC-SHA256 hash in constant time."""
    if not plaintext_key or not stored_hash or not pepper:
        return False
    candidate = hash_api_key(plaintext_key, pepper=pepper)
    return hmac.compare_digest(candidate, stored_hash)


def _decode_aes_key(raw_key: str) -> bytes:
    cleaned = raw_key.strip()
    if not cleaned:
        raise SecurityConfigError("PROVIDER_ENCRYPTION_KEY is not configured.")
    try:
        key_bytes = base64.urlsafe_b64decode(cleaned + "=" * (-len(cleaned) % 4))
    except Exception as exc:
        raise SecurityConfigError("PROVIDER_ENCRYPTION_KEY must be valid base64.") from exc
    if len(key_bytes) != _AES_KEY_SIZE:
        raise SecurityConfigError("PROVIDER_ENCRYPTION_KEY must decode to exactly 32 bytes.")
    return key_bytes


def parse_previous_encryption_keys(raw: str) -> dict[str, bytes]:
    """Parse rotated previous encryption keys from JSON object or CSV version:b64key."""
    cleaned = raw.strip()
    if not cleaned:
        return {}
    parsed: dict[str, str] = {}
    if cleaned.startswith("{"):
        data = json.loads(cleaned)
        if not isinstance(data, dict):
            raise SecurityConfigError(
                "PROVIDER_ENCRYPTION_KEYS_PREVIOUS JSON must be an object mapping version to key."
            )
        for k, v in data.items():
            parsed[str(k).strip()] = str(v).strip()
    else:
        for entry in cleaned.split(","):
            item = entry.strip()
            if not item:
                continue
            if ":" not in item:
                raise SecurityConfigError(
                    "PROVIDER_ENCRYPTION_KEYS_PREVIOUS entries must use 'version:base64key'."
                )
            version, key_b64 = item.split(":", 1)
            parsed[version.strip()] = key_b64.strip()
    return {version: _decode_aes_key(key_b64) for version, key_b64 in parsed.items() if version}


class CredentialEncryptor:
    """AES-256-GCM authenticated encryption for provider credentials with key versioning."""

    def __init__(
        self,
        *,
        active_key: bytes,
        active_version: str,
        previous_keys: dict[str, bytes] | None = None,
    ) -> None:
        if len(active_key) != _AES_KEY_SIZE:
            raise SecurityConfigError("AES-256-GCM key must be exactly 32 bytes.")
        if not active_version.strip():
            raise SecurityConfigError("Credential encryption key version must not be empty.")
        self.active_version = active_version.strip()
        self._keys: dict[str, bytes] = dict(previous_keys or {})
        self._keys[self.active_version] = active_key

    @classmethod
    def from_settings(cls, settings: Settings) -> CredentialEncryptor:
        """Build an encryptor from runtime application settings."""
        active_key = _decode_aes_key(settings.provider_encryption_key.get_secret_value())
        previous = parse_previous_encryption_keys(
            settings.provider_encryption_keys_previous.get_secret_value()
        )
        return cls(
            active_key=active_key,
            active_version=settings.provider_encryption_key_version,
            previous_keys=previous,
        )

    @staticmethod
    def _build_aad(organization_id: uuid.UUID, provider_id: uuid.UUID, version: str) -> bytes:
        return f"{organization_id}:{provider_id}:{version}".encode()

    def encrypt_credentials(
        self,
        payload: dict[str, Any],
        *,
        organization_id: uuid.UUID,
        provider_id: uuid.UUID,
    ) -> tuple[str, str]:
        """Encrypt a credential dict and return (ciphertext_b64, key_version)."""
        plaintext = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
        nonce = os.urandom(_NONCE_SIZE)
        aad = self._build_aad(organization_id, provider_id, self.active_version)
        cipher = AESGCM(self._keys[self.active_version])
        ciphertext = cipher.encrypt(nonce, plaintext, aad)
        encoded = base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")
        return encoded, self.active_version

    def decrypt_credentials(
        self,
        ciphertext_b64: str,
        *,
        key_version: str,
        organization_id: uuid.UUID,
        provider_id: uuid.UUID,
    ) -> dict[str, Any]:
        """Authenticate and decrypt stored provider credentials."""
        key = self._keys.get(key_version)
        if key is None:
            raise DecryptionError(f"Unknown credential encryption key version: {key_version}")
        try:
            raw = base64.urlsafe_b64decode(ciphertext_b64.encode("ascii"))
        except Exception as exc:
            raise DecryptionError("Stored credential ciphertext is corrupted.") from exc
        if len(raw) <= _NONCE_SIZE:
            raise DecryptionError("Stored credential ciphertext is truncated.")
        nonce, ciphertext = raw[:_NONCE_SIZE], raw[_NONCE_SIZE:]
        aad = self._build_aad(organization_id, provider_id, key_version)
        try:
            plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        except InvalidTag as exc:
            raise DecryptionError("Credential authentication failed.") from exc
        try:
            parsed = json.loads(plaintext.decode("utf-8"))
        except Exception as exc:
            raise DecryptionError("Decrypted credential payload is invalid JSON.") from exc
        if not isinstance(parsed, dict):
            raise DecryptionError("Decrypted credential payload must be a JSON object.")
        return parsed


def validate_outbound_url(
    raw_url: str,
    *,
    allow_private: bool = False,
    allow_loopback: bool = False,
    allowed_schemes: tuple[str, ...] = ("https", "http"),
    allowed_local_hosts: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1", "ollama"}),
) -> str:
    """Validate an outbound provider base URL against SSRF risks."""
    cleaned = raw_url.strip().rstrip("/")
    if not cleaned:
        raise UnsafeURLError("URL must not be empty.")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in allowed_schemes:
        raise UnsafeURLError(f"URL scheme '{parsed.scheme}' is not permitted.")
    if parsed.username or parsed.password:
        raise UnsafeURLError("URL must not embed credentials.")
    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UnsafeURLError("URL must include a hostname.")
    if hostname in _BLOCKED_METADATA_HOSTS:
        raise UnsafeURLError("Cloud metadata endpoints are blocked.")

    if allow_loopback and hostname in allowed_local_hosts:
        return cleaned

    if hostname == "localhost":
        if not allow_private:
            raise UnsafeURLError("Loopback provider URLs are not permitted.")
        return cleaned

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        return cleaned

    if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        raise UnsafeURLError("Link-local, multicast, or unspecified IP addresses are blocked.")
    if ip.is_loopback and not (allow_private or allow_loopback):
        raise UnsafeURLError("Loopback IP addresses are blocked.")
    if ip.is_private and not allow_private:
        raise UnsafeURLError("Private network IP addresses are blocked.")
    if ip.is_reserved and not allow_private:
        raise UnsafeURLError("Reserved IP addresses are blocked.")
    return cleaned
