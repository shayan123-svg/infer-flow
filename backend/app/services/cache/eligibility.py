"""Strict eligibility rules for exact and semantic caching."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.gateway.schemas import ChatCompletionRequest


@dataclass(frozen=True)
class CacheEligibility:
    eligible: bool
    reason: str


def check_exact_cache_eligibility(
    request: ChatCompletionRequest,
    *,
    globally_enabled: bool,
    org_enabled: bool,
) -> CacheEligibility:
    """Determine if a request is safely eligible for tenant-scoped exact caching."""
    opts = request.inferflow
    if opts.cache_enabled is False:
        return CacheEligibility(eligible=False, reason="disabled_by_request")
    if not globally_enabled and not org_enabled:
        return CacheEligibility(eligible=False, reason="cache_disabled")
    if opts.cache_enabled is not True and not org_enabled:
        return CacheEligibility(eligible=False, reason="opt_in_required")
    if request.stream:
        return CacheEligibility(eligible=False, reason="streaming_excluded")
    if opts.sensitive:
        return CacheEligibility(eligible=False, reason="sensitive_request")
    if opts.personalized or request.user:
        return CacheEligibility(eligible=False, reason="personalized_request")
    if opts.time_sensitive:
        return CacheEligibility(eligible=False, reason="time_sensitive_request")
    if request.tools or request.tool_choice is not None:
        return CacheEligibility(eligible=False, reason="tool_use_excluded")
    # Non-deterministic generation excluded unless explicitly zero temp or seeded.
    temp = request.temperature
    if temp is not None and temp > 0.0 and request.seed is None:
        return CacheEligibility(eligible=False, reason="non_deterministic_temperature")
    return CacheEligibility(eligible=True, reason="eligible")


def check_semantic_cache_eligibility(
    request: ChatCompletionRequest,
    *,
    globally_enabled: bool,
    org_enabled: bool,
    policy_allowed: bool,
) -> CacheEligibility:
    """Conservative eligibility checks for opt-in pgvector semantic cache."""
    opts = request.inferflow
    if not (globally_enabled or org_enabled):
        return CacheEligibility(eligible=False, reason="semantic_cache_disabled")
    if not org_enabled or not policy_allowed or not opts.semantic_cache_enabled:
        return CacheEligibility(eligible=False, reason="semantic_opt_in_required")
    if request.stream:
        return CacheEligibility(eligible=False, reason="streaming_excluded")
    if opts.sensitive:
        return CacheEligibility(eligible=False, reason="sensitive_request")
    if opts.personalized or request.user:
        return CacheEligibility(eligible=False, reason="personalized_request")
    if opts.time_sensitive:
        return CacheEligibility(eligible=False, reason="time_sensitive_request")
    if request.tools or request.tool_choice is not None:
        return CacheEligibility(eligible=False, reason="tool_use_excluded")
    if request.temperature is not None and request.temperature > 0.2 and request.seed is None:
        return CacheEligibility(eligible=False, reason="high_temperature_excluded")
    return CacheEligibility(eligible=True, reason="eligible")
