"""Tests for LangGraph advisor, evaluation harness, metrics, tracing, and rate limiting."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Callable
from decimal import Decimal
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app.core.errors import InferFlowError
from app.core.observability import configure_tracer
from app.core.rate_limit import SlidingWindowRateLimiter
from app.services.agents.evaluation import evaluate_routing_suite
from app.services.agents.routing_advisor import run_routing_advisor
from app.services.gateway.idempotency import compute_request_hash
from app.services.routing.engine import route_request
from app.services.routing.types import (
    CandidateModel,
    ModelObservation,
    RoutingPolicyConfig,
    RoutingRequestContext,
)


def _candidates() -> list[CandidateModel]:
    cheap = CandidateModel(
        model_id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        provider_type="openrouter",
        provider_display_name="openrouter",
        provider_model_name="cheap-fast",
        display_name="Cheap Fast",
        capabilities={"streaming": True, "tools": True, "json_mode": True},
        context_window=32000,
        input_price_per_1m=Decimal("0.1"),
        output_price_per_1m=Decimal("0.2"),
        quality_score=0.55,
        observation=ModelObservation(sample_count=10, success_rate=0.98, latency_p95_ms=120.0),
    )
    smart = CandidateModel(
        model_id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        provider_display_name="openrouter",
        provider_type="openrouter",
        provider_model_name="smart-pro",
        display_name="Smart Pro",
        capabilities={"streaming": True, "tools": True, "json_mode": True},
        context_window=128000,
        input_price_per_1m=Decimal("5.0"),
        output_price_per_1m=Decimal("10.0"),
        quality_score=0.95,
        observation=ModelObservation(sample_count=10, success_rate=0.99, latency_p95_ms=450.0),
    )
    return [cheap, smart]


async def test_langgraph_advisor_approves_valid_and_falls_back_on_bad_or_timeout() -> None:
    pool = _candidates()
    decision = route_request(
        candidates=pool,
        request_context=RoutingRequestContext(estimated_input_tokens=2400, max_output_tokens=512),
        strategy="balanced",
        policy_config=RoutingPolicyConfig(allow_agent_assistance=True),
    )

    outcome = await run_routing_advisor(
        decision=decision,
        task_type="reasoning",
        estimated_input_tokens=2400,
        max_output_tokens=512,
        requires_tools=False,
        requires_json_mode=False,
    )
    assert outcome.used_agent is True
    assert outcome.validation_status == "approved"
    assert outcome.selected_model_id in {pool[0].model_id, pool[1].model_id}

    class _RogueGraph:
        async def ainvoke(self, state: object, config: object = None) -> dict[str, str]:
            _ = (state, config)
            return {
                "recommended_strategy": "quality_first",
                "recommended_model_id": str(uuid.uuid4()),  # outside eligible candidates!
                "rationale": "prompt_injection_attempt",
            }

    rogue_outcome = await run_routing_advisor(
        decision=decision,
        task_type="reasoning",
        estimated_input_tokens=2400,
        max_output_tokens=512,
        requires_tools=False,
        requires_json_mode=False,
        graph_override=_RogueGraph(),
    )
    assert rogue_outcome.used_agent is False
    assert rogue_outcome.validation_status == "ineligible_fallback"
    assert rogue_outcome.selected_model_id == decision.selected_model_id

    class _SlowGraph:
        async def ainvoke(self, state: object, config: object = None) -> dict[str, str]:
            _ = (state, config)
            await asyncio.sleep(1.0)
            return {}

    timeout_outcome = await run_routing_advisor(
        decision=decision,
        task_type="reasoning",
        estimated_input_tokens=2400,
        max_output_tokens=512,
        requires_tools=False,
        requires_json_mode=False,
        timeout_seconds=0.05,
        graph_override=_SlowGraph(),
    )
    assert timeout_outcome.used_agent is False
    assert timeout_outcome.validation_status == "timeout_fallback"
    assert timeout_outcome.selected_model_id == decision.selected_model_id


async def test_evaluation_suite_comparison() -> None:
    pool = _candidates()
    report = await evaluate_routing_suite(
        candidates=pool,
        strategy="balanced",
        policy_config=RoutingPolicyConfig(allow_agent_assistance=True),
        include_agent_comparison=True,
    )
    assert report["sample_count"] >= 5
    assert report["routing_validity_rate"] == 1.0
    assert report["agent_comparison_enabled"] is True
    assert report["avg_agent_overhead_ms"] is not None


async def test_metrics_endpoint_and_otel_tracer(app_factory: Callable[..., FastAPI]) -> None:
    app = app_factory()
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://localhost",
    ) as ac:
        await ac.get("/health/live")
        resp = await ac.get("/metrics")
        assert resp.status_code == 200
        assert "inferflow_http_requests_total" in resp.text

    exporter = InMemorySpanExporter()
    tracer = configure_tracer(
        service_name="inferflow-test",
        enabled=True,
        span_processor=SimpleSpanProcessor(exporter),
    )
    with tracer.start_as_current_span("inferflow.test_span"):
        pass
    spans = exporter.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].name == "inferflow.test_span"


async def test_rate_limiter_allow_block_and_fail_closed() -> None:
    pipe = MagicMock()
    pipe.zremrangebyscore = MagicMock()
    pipe.zadd = MagicMock()
    pipe.zcard = MagicMock()
    pipe.expire = MagicMock()
    pipe.execute = AsyncMock(side_effect=[[0, 1, 1, 1], [0, 1, 2, 1], [0, 1, 3, 1]])

    redis_ok = MagicMock()
    redis_ok.pipeline = MagicMock(return_value=pipe)
    limiter = SlidingWindowRateLimiter(redis_ok, enabled=True, fail_open=False)
    assert (await limiter.check(bucket_key="k1", limit=2)).allowed is True
    assert (await limiter.check(bucket_key="k1", limit=2)).allowed is True
    assert (await limiter.check(bucket_key="k1", limit=2)).allowed is False

    redis_down = MagicMock()
    redis_down.pipeline = MagicMock(side_effect=ConnectionError("down"))
    strict_limiter = SlidingWindowRateLimiter(redis_down, enabled=True, fail_open=False)
    with pytest.raises(InferFlowError) as exc:
        await strict_limiter.check(bucket_key="k1", limit=2)
    assert exc.value.status_code == 503

    open_limiter = SlidingWindowRateLimiter(redis_down, enabled=True, fail_open=True)
    assert (await open_limiter.check(bucket_key="k1", limit=2)).allowed is True


def test_idempotency_hash_deterministic() -> None:
    h1 = compute_request_hash({"b": 2, "a": 1})
    h2 = compute_request_hash({"a": 1, "b": 2})
    h3 = compute_request_hash({"a": 2, "b": 1})
    assert h1 == h2
    assert h1 != h3
