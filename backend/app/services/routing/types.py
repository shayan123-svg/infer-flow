"""Typed schemas for deterministic routing policies, candidates, and explanations."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

RoutingStrategy = Literal["cheapest", "fastest", "quality_first", "balanced", "custom"]


class ScoreWeights(BaseModel):
    """Non-negative scoring weights for balanced/custom strategies."""

    model_config = ConfigDict(extra="forbid")

    quality: float = Field(default=0.35, ge=0.0, le=10.0)
    cost: float = Field(default=0.30, ge=0.0, le=10.0)
    latency: float = Field(default=0.20, ge=0.0, le=10.0)
    reliability: float = Field(default=0.15, ge=0.0, le=10.0)

    @model_validator(mode="after")
    def _ensure_nonzero_sum(self) -> ScoreWeights:
        if (self.quality + self.cost + self.latency + self.reliability) <= 0.0:
            raise ValueError("At least one routing weight must be greater than zero.")
        return self

    def normalized(self) -> tuple[float, float, float, float]:
        total = self.quality + self.cost + self.latency + self.reliability
        return (
            self.quality / total,
            self.cost / total,
            self.latency / total,
            self.reliability / total,
        )


class RoutingPolicyConfig(BaseModel):
    """Validated policy configuration stored in routing_policies.configuration."""

    model_config = ConfigDict(extra="forbid")

    weights: ScoreWeights = Field(default_factory=ScoreWeights)
    allowed_providers: list[str] | None = None
    denied_providers: list[str] = Field(default_factory=list)
    allowed_models: list[str] | None = None
    denied_models: list[str] = Field(default_factory=list)
    allowed_regions: list[str] | None = None
    require_local_only: bool = False
    required_capabilities: list[str] = Field(default_factory=list)
    max_estimated_cost_usd: float | None = Field(default=None, ge=0.0)
    max_latency_ms: float | None = Field(default=None, gt=0.0)
    require_known_pricing: bool = False
    require_known_latency: bool = False
    require_known_quality: bool = False
    min_reliability_samples: int = Field(default=3, ge=1, le=1000)
    fallback_enabled: bool = True
    max_fallbacks: int = Field(default=2, ge=0, le=5)
    allow_agent_assistance: bool = False
    allow_semantic_cache: bool = False
    semantic_cache_threshold: float | None = Field(default=None, ge=0.5, le=1.0)
    allow_cooldown_probe: bool = False


class ModelObservation(BaseModel):
    """Rolling reliability and latency observations for a model."""

    sample_count: int = 0
    success_rate: float | None = None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    in_cooldown: bool = False
    cooldown_reason: str | None = None


class CandidateModel(BaseModel):
    """Normalized candidate metadata passed into the deterministic routing engine."""

    model_id: uuid.UUID
    provider_id: uuid.UUID
    provider_type: str
    provider_display_name: str
    provider_region: str | None = None
    provider_enabled: bool = True
    provider_model_name: str
    display_name: str
    model_family: str = "unknown"
    capabilities: dict[str, Any] = Field(default_factory=dict)
    context_window: int | None = None
    max_output_tokens: int | None = None
    input_price_per_1m: Decimal | None = None
    output_price_per_1m: Decimal | None = None
    currency: str = "USD"
    pricing_source: str | None = None
    pricing_verified: bool = False
    quality_score: float | None = None
    enabled: bool = True
    observation: ModelObservation = Field(default_factory=ModelObservation)


class RoutingRequestContext(BaseModel):
    """Request-level attributes and hard constraints evaluated before scoring."""

    task_type: str = "general"
    estimated_input_tokens: int = Field(default=0, ge=0)
    max_output_tokens: int = Field(default=512, ge=1)
    requires_streaming: bool = False
    requires_tools: bool = False
    requires_json_mode: bool = False
    requires_vision: bool = False
    allowed_providers: list[str] | None = None
    allowed_models: list[str] | None = None
    max_cost_usd: float | None = Field(default=None, ge=0.0)
    max_latency_ms: float | None = Field(default=None, gt=0.0)
    require_local_only: bool = False
    allowed_regions: list[str] | None = None


class RejectedCandidate(BaseModel):
    """Explains why a registered model failed hard constraint checks."""

    model_id: str
    model_name: str
    provider_type: str
    reasons: list[str]


class ScoredCandidate(BaseModel):
    """Normalized scoring breakdown for an eligible candidate."""

    model_id: str
    model_name: str
    provider_type: str
    score: float
    estimated_cost_usd: float | None = None
    quality_norm: float
    cost_norm: float
    latency_norm: float
    reliability_norm: float
    confidence: float
    missing_signals: list[str] = Field(default_factory=list)


class RoutingDecision(BaseModel):
    """Reproducible, explainable routing decision record."""

    policy_id: str | None = None
    policy_name: str
    policy_version: int
    strategy: RoutingStrategy
    selected_model_id: uuid.UUID
    selected_model_name: str
    fallback_model_ids: list[uuid.UUID]
    scored_candidates: list[ScoredCandidate]
    rejected_candidates: list[RejectedCandidate]
    used_agent: bool = False
    agent_note: str | None = None
    weights_used: tuple[float, float, float, float]
