"""Tests for canonical cache keys, tenant isolation, eligibility, and embeddings."""

from __future__ import annotations

import uuid
from unittest.mock import AsyncMock

from app.services.cache.canonicalizer import (
    build_exact_cache_fingerprint,
    build_redis_cache_key,
)
from app.services.cache.eligibility import (
    check_exact_cache_eligibility,
    check_semantic_cache_eligibility,
)
from app.services.cache.exact_cache import ExactCacheService
from app.services.cache.semantic_cache import compute_local_embedding, cosine_similarity
from app.services.gateway.schemas import ChatCompletionRequest, ChatMessage, InferFlowRequestOptions


def test_exact_cache_fingerprint_tenant_and_param_isolation() -> None:
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    msgs = [{"role": "user", "content": "caf\u0065\u0301"}]  # decomposed e + acute
    msgs_nfc = [{"role": "user", "content": "caf\u00e9"}]  # composed NFC

    fp_a1 = build_exact_cache_fingerprint(
        organization_id=org_a,
        provider_type="openrouter",
        model_id="m1",
        messages=msgs,
        temperature=0.0,
        top_p=None,
        max_tokens=100,
        seed=42,
        stop=None,
        response_format={"b": 2, "a": 1},
        tools=None,
    )
    fp_a2 = build_exact_cache_fingerprint(
        organization_id=org_a,
        provider_type="openrouter",
        model_id="m1",
        messages=msgs_nfc,
        temperature=0.0,
        top_p=None,
        max_tokens=100,
        seed=42,
        stop=None,
        response_format={"a": 1, "b": 2},
        tools=None,
    )
    assert fp_a1 == fp_a2

    fp_b = build_exact_cache_fingerprint(
        organization_id=org_b,
        provider_type="openrouter",
        model_id="m1",
        messages=msgs_nfc,
        temperature=0.0,
        top_p=None,
        max_tokens=100,
        seed=42,
        stop=None,
        response_format={"a": 1, "b": 2},
        tools=None,
    )
    assert fp_a1 != fp_b

    fp_temp = build_exact_cache_fingerprint(
        organization_id=org_a,
        provider_type="openrouter",
        model_id="m1",
        messages=msgs_nfc,
        temperature=0.7,
        top_p=None,
        max_tokens=100,
        seed=42,
        stop=None,
        response_format={"a": 1, "b": 2},
        tools=None,
    )
    assert fp_a1 != fp_temp

    key_a = build_redis_cache_key(organization_id=org_a, namespace_version="v1", fingerprint=fp_a1)
    key_b = build_redis_cache_key(organization_id=org_b, namespace_version="v1", fingerprint=fp_b)
    assert str(org_a) in key_a
    assert key_a != key_b


def test_cache_eligibility_rules() -> None:
    base = ChatCompletionRequest(
        messages=[ChatMessage(role="user", content="hello")],
        temperature=0.0,
        inferflow=InferFlowRequestOptions(cache_enabled=True, semantic_cache_enabled=True),
    )
    assert (
        check_exact_cache_eligibility(base, globally_enabled=False, org_enabled=False).eligible
        is False
    )
    assert (
        check_exact_cache_eligibility(base, globally_enabled=True, org_enabled=True).eligible
        is True
    )

    sensitive = base.model_copy(
        update={"inferflow": InferFlowRequestOptions(cache_enabled=True, sensitive=True)}
    )
    assert (
        check_exact_cache_eligibility(sensitive, globally_enabled=True, org_enabled=True).eligible
        is False
    )

    streaming = base.model_copy(update={"stream": True})
    assert (
        check_exact_cache_eligibility(streaming, globally_enabled=True, org_enabled=True).eligible
        is False
    )

    rand_temp = base.model_copy(update={"temperature": 0.8, "seed": None})
    assert (
        check_exact_cache_eligibility(rand_temp, globally_enabled=True, org_enabled=True).eligible
        is False
    )

    # Semantic cache disabled by default or without policy opt-in
    assert (
        check_semantic_cache_eligibility(
            base, globally_enabled=False, org_enabled=False, policy_allowed=False
        ).eligible
        is False
    )
    assert (
        check_semantic_cache_eligibility(
            base, globally_enabled=False, org_enabled=True, policy_allowed=False
        ).eligible
        is False
    )
    assert (
        check_semantic_cache_eligibility(
            base, globally_enabled=False, org_enabled=True, policy_allowed=True
        ).eligible
        is True
    )


async def test_exact_cache_service_bounds_payload_and_invalidates_namespace() -> None:
    store: dict[str, str] = {}
    redis_mock = AsyncMock()

    async def _get(k: str) -> str | None:
        return store.get(k)

    async def _set(k: str, v: str, ex: int | None = None) -> bool:
        _ = ex
        store[k] = v
        return True

    redis_mock.get.side_effect = _get
    redis_mock.set.side_effect = _set

    cache = ExactCacheService(redis_mock, ttl_seconds=60, max_payload_bytes=50)
    org_id = uuid.uuid4()
    stored = await cache.set(
        organization_id=org_id,
        fingerprint="fp1",
        namespace_version="v1",
        payload={"big": "x" * 100},
    )
    assert stored is False

    cache_big = ExactCacheService(redis_mock, ttl_seconds=60, max_payload_bytes=1024)
    assert (
        await cache_big.set(
            organization_id=org_id,
            fingerprint="fp1",
            namespace_version="v1",
            payload={"ok": True},
        )
        is True
    )
    assert await cache_big.get(
        organization_id=org_id, fingerprint="fp1", namespace_version="v1"
    ) == {"ok": True}
    new_ns = await cache_big.invalidate_organization(org_id)
    assert new_ns != "v1"
    assert (
        await cache_big.get(organization_id=org_id, fingerprint="fp1", namespace_version=new_ns)
        is None
    )


def test_local_embeddings_deterministic_and_cosine() -> None:
    v1 = compute_local_embedding("Explain distributed consensus", dim=64)
    v2 = compute_local_embedding("explain  distributed consensus", dim=64)
    v3 = compute_local_embedding("chocolate cake recipe baking oven", dim=64)
    assert v1 == v2
    assert len(v1) == 64
    assert cosine_similarity(v1, v2) > 0.999
    assert cosine_similarity(v1, v3) < 0.7
