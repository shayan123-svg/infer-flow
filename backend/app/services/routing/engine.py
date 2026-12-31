"""Deterministic hard-constraint filtering, normalized scoring, and explanation builder."""

from __future__ import annotations

import uuid
from decimal import Decimal

from fastapi import status

from app.core.errors import InferFlowError
from app.services.routing.types import (
    CandidateModel,
    RejectedCandidate,
    RoutingDecision,
    RoutingPolicyConfig,
    RoutingRequestContext,
    RoutingStrategy,
    ScoredCandidate,
)

_MILLION = Decimal("1000000")


def _estimate_worst_case_cost_usd(
    candidate: CandidateModel,
    *,
    estimated_input_tokens: int,
    max_output_tokens: int,
) -> float | None:
    if candidate.input_price_per_1m is None or candidate.output_price_per_1m is None:
        return None
    total = (
        (Decimal(estimated_input_tokens) * candidate.input_price_per_1m)
        + (Decimal(max_output_tokens) * candidate.output_price_per_1m)
    ) / _MILLION
    return float(total)


def _check_hard_constraints(
    candidate: CandidateModel,
    *,
    policy: RoutingPolicyConfig,
    req: RoutingRequestContext,
) -> tuple[list[str], float | None]:
    """Return (rejection_reasons, worst_case_estimated_cost_usd)."""
    reasons: list[str] = []

    if not candidate.enabled:
        reasons.append("model_disabled")
    if not candidate.provider_enabled:
        reasons.append("provider_disabled")

    provider_type = candidate.provider_type.lower()
    model_identifiers = {str(candidate.model_id), candidate.provider_model_name}

    denied_providers = {p.lower() for p in policy.denied_providers}
    if provider_type in denied_providers:
        reasons.append("provider_denied_by_policy")

    if policy.allowed_providers is not None:
        allowed_pol = {p.lower() for p in policy.allowed_providers}
        if provider_type not in allowed_pol:
            reasons.append("provider_not_allowed_by_policy")

    if req.allowed_providers is not None:
        allowed_req = {p.lower() for p in req.allowed_providers}
        if provider_type not in allowed_req:
            reasons.append("provider_not_allowed_by_request")

    denied_models = set(policy.denied_models)
    if model_identifiers & denied_models:
        reasons.append("model_denied_by_policy")

    if policy.allowed_models is not None and not (model_identifiers & set(policy.allowed_models)):
        reasons.append("model_not_allowed_by_policy")

    if req.allowed_models is not None and not (model_identifiers & set(req.allowed_models)):
        reasons.append("model_not_allowed_by_request")

    if (policy.require_local_only or req.require_local_only) and provider_type != "ollama":
        reasons.append("local_only_constraint_failed")

    allowed_regions = (
        req.allowed_regions if req.allowed_regions is not None else policy.allowed_regions
    )
    if allowed_regions is not None:
        region_set = {r.lower() for r in allowed_regions}
        cand_region = (candidate.provider_region or "").lower()
        if not cand_region or cand_region not in region_set:
            reasons.append("region_constraint_failed")

    # Explicit capability checks: unknown/missing/False is NEVER assumed True.
    required_caps = set(policy.required_capabilities)
    if req.requires_streaming:
        required_caps.add("streaming")
    if req.requires_tools:
        required_caps.add("tools")
    if req.requires_json_mode:
        required_caps.add("json_mode")
    if req.requires_vision:
        required_caps.add("vision")

    for cap in sorted(required_caps):
        if candidate.capabilities.get(cap) is not True:
            reasons.append(f"missing_capability:{cap}")

    # Context window and output-token constraints
    required_context = req.estimated_input_tokens + req.max_output_tokens
    if candidate.context_window is not None and required_context > candidate.context_window:
        reasons.append("context_window_exceeded")
    if (
        candidate.max_output_tokens is not None
        and req.max_output_tokens > candidate.max_output_tokens
    ):
        reasons.append("max_output_tokens_exceeded")

    # Health cooldown circuit breaker
    if candidate.observation.in_cooldown and not policy.allow_cooldown_probe:
        reasons.append("model_in_cooldown")

    # Cost constraint
    estimated_cost = _estimate_worst_case_cost_usd(
        candidate,
        estimated_input_tokens=req.estimated_input_tokens,
        max_output_tokens=req.max_output_tokens,
    )
    if policy.require_known_pricing and estimated_cost is None:
        reasons.append("unknown_pricing")

    effective_max_cost: float | None = None
    if policy.max_estimated_cost_usd is not None and req.max_cost_usd is not None:
        effective_max_cost = min(policy.max_estimated_cost_usd, req.max_cost_usd)
    elif req.max_cost_usd is not None:
        effective_max_cost = req.max_cost_usd
    elif policy.max_estimated_cost_usd is not None:
        effective_max_cost = policy.max_estimated_cost_usd

    if effective_max_cost is not None:
        if estimated_cost is None:
            reasons.append("unknown_cost_cannot_satisfy_max_cost")
        elif estimated_cost > effective_max_cost:
            reasons.append("max_cost_exceeded")

    # Latency constraint
    obs = candidate.observation
    has_enough_samples = obs.sample_count >= policy.min_reliability_samples
    observed_latency = obs.latency_p95_ms if obs.latency_p95_ms is not None else obs.latency_p50_ms
    if policy.require_known_latency and (not has_enough_samples or observed_latency is None):
        reasons.append("unknown_latency")

    effective_max_latency: float | None = None
    if policy.max_latency_ms is not None and req.max_latency_ms is not None:
        effective_max_latency = min(policy.max_latency_ms, req.max_latency_ms)
    elif req.max_latency_ms is not None:
        effective_max_latency = req.max_latency_ms
    elif policy.max_latency_ms is not None:
        effective_max_latency = policy.max_latency_ms

    if (
        effective_max_latency is not None
        and has_enough_samples
        and observed_latency is not None
        and observed_latency > effective_max_latency
    ):
        reasons.append("max_latency_exceeded")

    if policy.require_known_quality and candidate.quality_score is None:
        reasons.append("unknown_quality")

    return reasons, estimated_cost


def _strategy_weights(
    strategy: RoutingStrategy,
    policy: RoutingPolicyConfig,
) -> tuple[float, float, float, float]:
    if strategy == "cheapest":
        return (0.0, 1.0, 0.0, 0.0)
    if strategy == "fastest":
        return (0.0, 0.0, 1.0, 0.0)
    if strategy == "quality_first":
        return (1.0, 0.0, 0.0, 0.0)
    return policy.weights.normalized()


def _minmax_normalize(values: dict[uuid.UUID, float]) -> dict[uuid.UUID, float]:
    if not values:
        return {}
    lo = min(values.values())
    hi = max(values.values())
    span = hi - lo
    if span <= 1e-12:
        return {k: 0.0 for k in values}
    return {k: (v - lo) / span for k, v in values.items()}


def route_request(
    *,
    candidates: list[CandidateModel],
    request_context: RoutingRequestContext,
    strategy: RoutingStrategy,
    policy_config: RoutingPolicyConfig,
    policy_name: str = "balanced",
    policy_version: int = 1,
    policy_id: uuid.UUID | None = None,
) -> RoutingDecision:
    """Apply hard constraints first, score eligible candidates deterministically, and explain."""
    eligible: list[tuple[CandidateModel, float | None]] = []
    rejected: list[RejectedCandidate] = []

    for candidate in candidates:
        reasons, est_cost = _check_hard_constraints(
            candidate,
            policy=policy_config,
            req=request_context,
        )
        if reasons:
            rejected.append(
                RejectedCandidate(
                    model_id=str(candidate.model_id),
                    model_name=candidate.provider_model_name,
                    provider_type=candidate.provider_type,
                    reasons=reasons,
                )
            )
        else:
            eligible.append((candidate, est_cost))

    if not eligible:
        raise InferFlowError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="no_eligible_model",
            message=(
                f"No eligible model satisfied the routing constraints "
                f"({len(rejected)} candidate(s) rejected)."
            ),
            retryable=False,
        )

    known_costs: dict[uuid.UUID, float] = {
        c.model_id: cost for c, cost in eligible if cost is not None
    }
    known_latencies: dict[uuid.UUID, float] = {}
    for c, _ in eligible:
        obs = c.observation
        lat = obs.latency_p95_ms if obs.latency_p95_ms is not None else obs.latency_p50_ms
        if obs.sample_count >= policy_config.min_reliability_samples and lat is not None:
            known_latencies[c.model_id] = lat

    norm_costs = _minmax_normalize(known_costs)
    norm_latencies = _minmax_normalize(known_latencies)
    w_q, w_c, w_l, w_r = _strategy_weights(strategy, policy_config)

    scored: list[ScoredCandidate] = []
    for c, est_cost in eligible:
        missing: list[str] = []

        if c.quality_score is not None:
            q_norm = max(0.0, min(1.0, c.quality_score))
        else:
            q_norm = 0.5
            missing.append("quality")

        if c.model_id in norm_costs:
            c_norm = norm_costs[c.model_id]
        else:
            c_norm = 0.5
            missing.append("cost")

        if c.model_id in norm_latencies:
            l_norm = norm_latencies[c.model_id]
        else:
            l_norm = 0.5
            missing.append("latency")

        if (
            c.observation.sample_count >= policy_config.min_reliability_samples
            and c.observation.success_rate is not None
        ):
            r_norm = max(0.0, min(1.0, c.observation.success_rate))
        else:
            r_norm = 0.5
            missing.append("reliability")

        if c.context_window is None:
            missing.append("context_window")

        raw_score = (w_q * q_norm) - (w_c * c_norm) - (w_l * l_norm) + (w_r * r_norm)
        confidence = round(
            max(0.0, 1.0 - (0.15 * len([m for m in missing if m != "context_window"]))), 4
        )
        scored.append(
            ScoredCandidate(
                model_id=str(c.model_id),
                model_name=c.provider_model_name,
                provider_type=c.provider_type,
                score=round(raw_score, 6),
                estimated_cost_usd=round(est_cost, 8) if est_cost is not None else None,
                quality_norm=round(q_norm, 6),
                cost_norm=round(c_norm, 6),
                latency_norm=round(l_norm, 6),
                reliability_norm=round(r_norm, 6),
                confidence=confidence,
                missing_signals=missing,
            )
        )

    # Deterministic tie-breaking: highest score, then model name, then model ID.
    scored.sort(key=lambda item: (-item.score, item.model_name, item.model_id))
    winner = scored[0]
    fallbacks: list[uuid.UUID] = []
    if policy_config.fallback_enabled and policy_config.max_fallbacks > 0:
        fallbacks = [
            uuid.UUID(item.model_id) for item in scored[1 : 1 + policy_config.max_fallbacks]
        ]

    return RoutingDecision(
        policy_id=str(policy_id) if policy_id is not None else None,
        policy_name=policy_name,
        policy_version=policy_version,
        strategy=strategy,
        selected_model_id=uuid.UUID(winner.model_id),
        selected_model_name=winner.model_name,
        fallback_model_ids=fallbacks,
        scored_candidates=scored,
        rejected_candidates=sorted(rejected, key=lambda r: (r.model_name, r.model_id)),
        weights_used=(round(w_q, 4), round(w_c, 4), round(w_l, 4), round(w_r, 4)),
    )


def validate_recommended_model(
    recommended_model_id: str | None,
    decision: RoutingDecision,
) -> uuid.UUID | None:
    """Ensure any agent-recommended model is strictly inside the eligible scored candidate set."""
    if not recommended_model_id:
        return None
    eligible_ids = {item.model_id for item in decision.scored_candidates}
    if recommended_model_id not in eligible_ids:
        return None
    try:
        return uuid.UUID(recommended_model_id)
    except ValueError:
        return None
