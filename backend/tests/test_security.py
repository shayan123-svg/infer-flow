"""Tests for Argon2id passwords, JWT sessions, API keys, AES-256-GCM encryption, and SSRF."""

from __future__ import annotations

import base64
import os
import uuid

import pytest

from app.core.security import (
    CredentialEncryptor,
    DecryptionError,
    SecurityConfigError,
    TokenError,
    UnsafeURLError,
    create_access_token,
    decode_access_token,
    generate_api_key,
    hash_password,
    needs_password_rehash,
    parse_previous_encryption_keys,
    validate_outbound_url,
    verify_api_key,
    verify_password,
)


def test_argon2id_password_hashing_and_verification() -> None:
    hashed = hash_password("correct-horse-battery-staple")
    assert hashed.startswith("$argon2id$")
    assert verify_password("correct-horse-battery-staple", hashed) is True
    assert verify_password("wrong-password", hashed) is False
    assert verify_password("", hashed) is False
    assert needs_password_rehash(hashed) is False


def test_jwt_session_roundtrip_and_tamper_rejection() -> None:
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    secret = "a-very-strong-test-secret-value-123"
    token, expires_at = create_access_token(
        user_id=user_id,
        organization_id=org_id,
        role="admin",
        secret=secret,
        expires_minutes=15,
    )
    assert expires_at is not None
    claims = decode_access_token(token, secret=secret)
    assert claims.user_id == user_id
    assert claims.organization_id == org_id
    assert claims.role == "admin"

    with pytest.raises(TokenError):
        decode_access_token(token, secret="different-strong-secret-value-456")

    with pytest.raises(TokenError):
        decode_access_token(token + "tamper", secret=secret)

    expired_token, _ = create_access_token(
        user_id=user_id,
        organization_id=org_id,
        role="viewer",
        secret=secret,
        expires_minutes=-1,
    )
    with pytest.raises(TokenError):
        decode_access_token(expired_token, secret=secret)

    with pytest.raises(SecurityConfigError):
        create_access_token(
            user_id=user_id,
            organization_id=org_id,
            role="viewer",
            secret="short",
        )


def test_api_key_generation_hashing_and_verification() -> None:
    pepper = "test-server-pepper-value"
    plaintext, prefix, key_hash = generate_api_key(pepper=pepper)
    assert plaintext.startswith("ifk_")
    assert plaintext.startswith(prefix)
    assert plaintext not in key_hash
    assert verify_api_key(plaintext, key_hash, pepper=pepper) is True
    assert verify_api_key(plaintext + "x", key_hash, pepper=pepper) is False
    assert verify_api_key(plaintext, key_hash, pepper="wrong-pepper") is False


def test_aes_gcm_encryption_aad_binding_and_key_rotation() -> None:
    key_v1 = os.urandom(32)
    key_v2 = os.urandom(32)
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    prov_id = uuid.uuid4()

    enc_v1 = CredentialEncryptor(active_key=key_v1, active_version="v1")
    ciphertext, version = enc_v1.encrypt_credentials(
        {"api_key": "sk-secret-provider-key"},
        organization_id=org_a,
        provider_id=prov_id,
    )
    assert version == "v1"
    assert "sk-secret-provider-key" not in ciphertext

    decrypted = enc_v1.decrypt_credentials(
        ciphertext,
        key_version="v1",
        organization_id=org_a,
        provider_id=prov_id,
    )
    assert decrypted == {"api_key": "sk-secret-provider-key"}

    # Tenant swap (AAD mismatch) must fail authentication.
    with pytest.raises(DecryptionError):
        enc_v1.decrypt_credentials(
            ciphertext,
            key_version="v1",
            organization_id=org_b,
            provider_id=prov_id,
        )

    # Key rotation: v2 encryptor can still decrypt v1 ciphertext when previous_keys supplied.
    v1_b64 = base64.urlsafe_b64encode(key_v1).decode("ascii")
    prev = parse_previous_encryption_keys(f"v1:{v1_b64}")
    enc_v2 = CredentialEncryptor(active_key=key_v2, active_version="v2", previous_keys=prev)
    rotated_decrypt = enc_v2.decrypt_credentials(
        ciphertext,
        key_version="v1",
        organization_id=org_a,
        provider_id=prov_id,
    )
    assert rotated_decrypt == {"api_key": "sk-secret-provider-key"}

    with pytest.raises(DecryptionError):
        enc_v2.decrypt_credentials(
            ciphertext,
            key_version="v99",
            organization_id=org_a,
            provider_id=prov_id,
        )


def test_ssrf_url_validation() -> None:
    assert validate_outbound_url("https://api.openai.com/v1/") == "https://api.openai.com/v1"
    assert (
        validate_outbound_url("http://127.0.0.1:11434", allow_loopback=True)
        == "http://127.0.0.1:11434"
    )
    assert (
        validate_outbound_url("http://localhost:11434", allow_loopback=True)
        == "http://localhost:11434"
    )

    blocked_urls = [
        "ftp://example.com/v1",
        "https://user:pass@api.openai.com/v1",
        "http://169.254.169.254/latest/meta-data",
        "http://metadata.google.internal/computeMetadata/v1",
        "http://127.0.0.1:8000",
        "http://localhost:5432",
        "http://10.0.0.1/v1",
        "http://172.16.0.5/v1",
        "http://192.168.1.1/v1",
        "http://0.0.0.0:8000",
    ]
    for bad in blocked_urls:
        with pytest.raises(UnsafeURLError):
            validate_outbound_url(bad)
