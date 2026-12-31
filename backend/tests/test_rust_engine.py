"""Cross-language correctness, edge-case, and safety tests for `inferflow_rust_engine`."""

from __future__ import annotations

import json
import math
import uuid

import pytest

from app import rust_engine
from app.rust_engine import (
    _py_build_redis_cache_key,
    _py_canonicalize_json,
    _py_compute_local_embedding,
    _py_normalize_text,
    _py_sha256_canonical_json,
    _PyBoundedEventDedup,
    _PyLatencyAggregator,
)
from app.services.cache.canonicalizer import build_exact_cache_fingerprint
from app.services.cache.semantic_cache import compute_local_embedding as ref_semantic_embedding


def test_engine_reports_rust_backend_when_installed() -> None:
    if not rust_engine.RUST_ENGINE_AVAILABLE:
        pytest.skip("inferflow_rust_engine native module is not built in this environment.")
    assert rust_engine.ENGINE_BACKEND == "rust"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "hello world",
        "caf\u0065\u0301 au lait",
        "caf\u00e9 au lait",
        "日本語のテスト文字列 🚀🔥",
        "a\u0300\u0327e\u0301o\u0308u\u0302",
        "line1\n\tline2\r\nline3",
        'special "quotes" \\ backslash \x00 control',
        "x" * 2048,
    ],
)
def test_normalize_text_and_embedding_parity(text: str) -> None:
    assert rust_engine.normalize_text(text) == _py_normalize_text(text)
    rs_emb = rust_engine.compute_local_embedding(text, 64)
    py_emb = _py_compute_local_embedding(text, 64)
    svc_emb = ref_semantic_embedding(text, dim=64)
    assert len(rs_emb) == 64
    for a, b, c in zip(rs_emb, py_emb, svc_emb, strict=True):
        assert math.isclose(a, b, abs_tol=1e-7)
        assert math.isclose(a, c, abs_tol=1e-7)


def test_canonical_json_and_sha256_exact_parity() -> None:
    org_id = uuid.uuid4()
    material = {
        "namespace_version": "v1",
        "organization_id": str(org_id),
        "provider_type": "openrouter",
        "model_id": "model-1",
        "prompt_version": "v1",
        "policy_version": 2,
        "messages": [
            {"content": "caf\u0065\u0301 and 日本語 🚀", "role": "user"},
            {"role": "assistant", "content": 'ok "quoted"\nline2'},
        ],
        "temperature": 0.0,
        "top_p": None,
        "max_tokens": 512,
        "seed": 7,
        "stop": ["END", "STOP"],
        "response_format": {"type": "json_object", "z": 1, "a": 2},
        "tools": [{"name": "lookup", "args": {"b": True, "a": False}}],
    }
    raw_json = json.dumps(material, ensure_ascii=False)
    assert rust_engine.canonicalize_json(raw_json) == _py_canonicalize_json(raw_json)
    assert rust_engine.sha256_canonical_json(raw_json) == _py_sha256_canonical_json(raw_json)

    # Verify exact parity with existing gateway canonicalizer helper.
    helper_fp = build_exact_cache_fingerprint(
        organization_id=org_id,
        provider_type="openrouter",
        model_id="model-1",
        messages=material["messages"],  # type: ignore[arg-type]
        temperature=0.0,
        top_p=None,
        max_tokens=512,
        seed=7,
        stop=["END", "STOP"],
        response_format=material["response_format"],  # type: ignore[arg-type]
        tools=material["tools"],  # type: ignore[arg-type]
        prompt_version="v1",
        policy_version=2,
        namespace_version="v1",
    )
    assert rust_engine.sha256_canonical_json(raw_json) == helper_fp


def test_redis_cache_key_parity_and_validation() -> None:
    assert rust_engine.build_redis_cache_key("org-1", "v1", "abc") == _py_build_redis_cache_key(
        "org-1", "v1", "abc"
    )
    with pytest.raises(ValueError):
        rust_engine.build_redis_cache_key("org:bad", "v1", "abc")
    with pytest.raises(ValueError):
        rust_engine.build_redis_cache_key("", "v1", "abc")


def test_malformed_deep_and_invalid_inputs_rejected() -> None:
    with pytest.raises(ValueError):
        rust_engine.canonicalize_json("{malformed")
    deep = ("[" * 70) + ("]" * 70)
    with pytest.raises(ValueError):
        rust_engine.canonicalize_json(deep)
    with pytest.raises(ValueError):
        rust_engine.compute_local_embedding("hi", 0)
    with pytest.raises(ValueError):
        rust_engine.compute_local_embedding("hi", 5000)


def test_dedup_and_latency_aggregator_parity() -> None:
    d_rs = rust_engine.BoundedEventDedup(3)
    d_py = _PyBoundedEventDedup(3)
    for event in ["e1", "e2", "e1", "e3", "e4", "e2", "e1", "e4"]:
        assert d_rs.check_and_insert(event) == d_py.check_and_insert(event)
        assert len(d_rs) == len(d_py)
    for probe in ["e1", "e2", "e3", "e4"]:
        assert d_rs.contains(probe) == d_py.contains(probe)
    with pytest.raises(ValueError):
        d_rs.check_and_insert("")
    with pytest.raises(ValueError):
        d_rs.check_and_insert("x" * 600)

    a_rs = rust_engine.LatencyAggregator(50)
    a_py = _PyLatencyAggregator(50)
    samples = [float((i * 17) % 113) + 0.125 for i in range(80)]
    a_rs.record_batch(samples)
    a_py.record_batch(samples)
    assert len(a_rs) == len(a_py) == 50
    assert a_rs.summary() == a_py.summary()
    with pytest.raises(ValueError):
        a_rs.record(-5.0)
    with pytest.raises(ValueError):
        a_rs.record(float("nan"))
