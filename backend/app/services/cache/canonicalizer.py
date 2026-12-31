"""Canonical request normalization and exact cache fingerprinting.

Delegates hot-path Unicode NFC normalization and canonical SHA-256 hashing to the
native PyO3 Rust extension (`inferflow_rust_engine`) when installed, falling back
to the identical pure-Python reference otherwise.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from app import rust_engine


def normalize_text(text: str) -> str:
    """Apply deterministic Unicode NFC normalization without stripping meaningful whitespace."""
    return rust_engine.normalize_text(text)


def canonicalize_value(value: Any) -> Any:
    """Recursively normalize strings, mappings, and sequences for deterministic hashing."""
    if isinstance(value, str):
        return normalize_text(value)
    if isinstance(value, dict):
        return {str(k): canonicalize_value(value[k]) for k in sorted(value.keys(), key=str)}
    if isinstance(value, (list, tuple)):
        return [canonicalize_value(item) for item in value]
    return value


def build_exact_cache_fingerprint(
    *,
    organization_id: uuid.UUID,
    provider_type: str,
    model_id: str,
    messages: list[dict[str, Any]],
    temperature: float | None,
    top_p: float | None,
    max_tokens: int | None,
    seed: int | None,
    stop: list[str] | None,
    response_format: dict[str, Any] | None,
    tools: list[dict[str, Any]] | None,
    prompt_version: str = "v1",
    policy_version: int = 1,
    namespace_version: str = "v1",
) -> str:
    """Build a SHA-256 cache key covering every response-affecting dimension (no secrets)."""
    material = {
        "namespace_version": namespace_version,
        "organization_id": str(organization_id),
        "provider_type": provider_type,
        "model_id": model_id,
        "prompt_version": prompt_version,
        "policy_version": policy_version,
        "messages": messages,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "seed": seed,
        "stop": stop,
        "response_format": response_format,
        "tools": tools,
    }
    raw_json = json.dumps(material, separators=(",", ":"), ensure_ascii=False)
    return rust_engine.sha256_canonical_json(raw_json)


def build_redis_cache_key(
    *,
    organization_id: uuid.UUID,
    namespace_version: str,
    fingerprint: str,
) -> str:
    """Construct a tenant-namespaced Redis key preventing cross-tenant collisions."""
    return rust_engine.build_redis_cache_key(
        str(organization_id),
        namespace_version,
        fingerprint,
    )
