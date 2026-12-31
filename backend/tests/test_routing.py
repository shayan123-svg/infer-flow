"""Deterministic routing engine invariants and usage accounting tests."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.core.errors import InferFlowError
from app.services.providers.base import NormalizedChatMessage, NormalizedUsage
from app.services.routing.engine import route_request, validate_recommended_model
from app.services.routing.types import (
    CandidateModel,
    ModelObservation,
    RoutingPolicyConfig,
    RoutingRequestContext,
    ScoreWeights,
)
from app.services.usage import estimate_cost_usd, finalize_usage


def _make_candidate(
    name: str,
    *,
    provider_type: str = "openrouter",
    region: str | None = "us",
    capabilities: dict[str, bool] | None = None,
    context_window: int | None = 16000,
    in_price: str | None = "1.0",
    out_price: str | None = "2.0",
    quality: float | None = 0.8,
    latency_p95: float | None = 300.0,
    samples: int = 10,
    success_rate: float | None = 0.99,
    in_cooldown: bool = False,
    enabled: bool = True,
) -> CandidateModel:
    return CandidateModel(
        model_id=uuid.uuid4(),
        provider_id=uuid.uuid4(),
        provider_type=provider_type,
        provider_display_name=provider_type,
        provider_region=region,
        provider_model_name=name,
        display_name=name,
        capabilities=capabilities
        if capabilities is not None
        else {"streaming": True, "tools": True},
        context_window=context_window,
        input_price_per_1m=Decimal(in_price) if in_price is not None else None,
        output_price_per_1m=Decimal(out_price) if out_price is not None else None,
        quality_score=quality,
        enabled=enabled,
        observation=ModelObservation(
            sample_count=samples,
            success_rate=success_rate,
            latency_p95_ms=latency_p95,
            in_cooldown=in_cooldown,
        ),
    )


def test_hard_constraints_always_beat_score_and_unknown_capability_rejected() -> None:
    cheap_no_tools = _make_candidate(
        "cheap-unknown-tools",
        capabilities={"streaming": True},  # tools unknown -> must NOT be assumed True
        in_price="0.01",
        out_price="0.01",
        quality=0.99,
    )
    capable = _make_candidate(
        "capable-model",
        capabilities={"streaming": True, "tools": True, "json_mode": True},
        in_price="2.0",
        out_price="4.0",
        quality=0.7,
    )
    cooling = _make_candidate("cooling-model", in_cooldown=True)
    decision = route_request(
        candidates=[cheap_no_tools, capable, cooling],
        request_context=RoutingRequestContext(
            estimated_input_tokens=100,
            max_output_tokens=200,
            requires_tools=True,
        ),
        strategy="cheapest",
        policy_config=RoutingPolicyConfig(),
        policy_version=3,
    )
    assert decision.selected_model_id == capable.model_id
    assert decision.policy_version == 3
    rejected_by_name = {r.model_name: r.reasons for r in decision.rejected_candidates}
    assert "missing_capability:tools" in rejected_by_name["cheap-unknown-tools"]
    assert "model_in_cooldown" in rejected_by_name["cooling-model"]


def test_unknown_pricing_rejected_under_max_cost_and_empty_returns_422() -> None:
    unknown_price = _make_candidate("unknown-price", in_price=None, out_price=None)
    too_expensive = _make_candidate("expensive", in_price="100.0", out_price="200.0")
    with pytest.raises(InferFlowError) as exc:
        route_request(
            candidates=[unknown_price, too_expensive],
            request_context=RoutingRequestContext(
                estimated_input_tokens=1000,
                max_output_tokens=1000,
                max_cost_usd=0.01,
            ),
            strategy="cheapest",
            policy_config=RoutingPolicyConfig(),
        )
    assert exc.value.status_code == 422
    assert exc.value.code == "no_eligible_model"


def test_strategies_and_deterministic_repeatability() -> None:
    cheap = _make_candidate("cheap", in_price="0.1", out_price="0.2", latency_p95=900, quality=0.5)
    fast = _make_candidate("fast", in_price="2.0", out_price="4.0", latency_p95=80, quality=0.6)
    smart = _make_candidate(
        "smart", in_price="5.0", out_price="10.0", latency_p95=500, quality=0.98
    )
    pool = [smart, fast, cheap]
    ctx = RoutingRequestContext(estimated_input_tokens=500, max_output_tokens=500)

    d_cheap = route_request(
        candidates=pool,
        request_context=ctx,
        strategy="cheapest",
        policy_config=RoutingPolicyConfig(),
    )
    assert d_cheap.selected_model_id == cheap.model_id

    d_fast = route_request(
        candidates=pool,
        request_context=ctx,
        strategy="fastest",
        policy_config=RoutingPolicyConfig(),
    )
    assert d_fast.selected_model_id == fast.model_id

    d_qual = route_request(
        candidates=pool,
        request_context=ctx,
        strategy="quality_first",
        policy_config=RoutingPolicyConfig(),
    )
    assert d_qual.selected_model_id == smart.model_id

    d_custom_1 = route_request(
        candidates=pool,
        request_context=ctx,
        strategy="custom",
        policy_config=RoutingPolicyConfig(
            weights=ScoreWeights(quality=0.8, cost=0.1, latency=0.05, reliability=0.05)
        ),
    )
    d_custom_2 = route_request(
        candidates=list(reversed(pool)),
        request_context=ctx,
        strategy="custom",
        policy_config=RoutingPolicyConfig(
            weights=ScoreWeights(quality=0.8, cost=0.1, latency=0.05, reliability=0.05)
        ),
    )
    assert d_custom_1.selected_model_id == d_custom_2.selected_model_id
    assert validate_recommended_model(str(uuid.uuid4()), d_custom_1) is None
    assert validate_recommended_model(str(smart.model_id), d_custom_1) == smart.model_id


def test_local_only_and_region_constraints() -> None:
    cloud = _make_candidate("cloud", provider_type="openrouter", region="us")
    local = _make_candidate("local-llama", provider_type="ollama", region="local")
    decision = route_request(
        candidates=[cloud, local],
        request_context=RoutingRequestContext(require_local_only=True),
        strategy="balanced",
        policy_config=RoutingPolicyConfig(),
    )
    assert decision.selected_model_id == local.model_id


def test_usage_distinguishes_reported_vs_estimated_and_cost_calculation() -> None:
    messages = [NormalizedChatMessage(role="user", content="hello world")]
    reported = finalize_usage(
        NormalizedUsage(
            input_tokens=10, output_tokens=5, total_tokens=15, source="provider_reported"
        ),
        messages=messages,
        output_text="hi",
    )
    assert reported.source == "provider_reported"
    assert reported.total_tokens == 15

    estimated = finalize_usage(
        NormalizedUsage(source="unknown"),
        messages=messages,
        output_text="response text",
    )
    assert estimated.source == "estimated"
    assert estimated.total_tokens is not None and estimated.total_tokens > 0

    cost = estimate_cost_usd(
        input_tokens=1_000_000,
        output_tokens=500_000,
        input_price_per_1m=Decimal("2.0"),
        output_price_per_1m=Decimal("6.0"),
    )
    assert cost == Decimal("5.00000000")
    assert (
        estimate_cost_usd(
            input_tokens=10,
            output_tokens=10,
            input_price_per_1m=None,
            output_price_per_1m=Decimal("1.0"),
        )
        is None
    )
