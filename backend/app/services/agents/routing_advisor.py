"""Bounded LangGraph routing-assistance workflow with deterministic policy validation.

The advisor is strictly optional, typed, non-authoritative, and has zero access to
shell, filesystem, SQL, arbitrary URLs, or credentials. Any timeout, error, or invalid
recommendation safely falls back to the deterministic routing decision.
"""

from __future__ import annotations

import asyncio
import time
import uuid
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from app.services.routing.engine import validate_recommended_model
from app.services.routing.types import RoutingDecision, RoutingStrategy


class AdvisorRecommendation(BaseModel):
    """Strict output schema accepted from the recommendation node."""

    model_config = ConfigDict(extra="forbid")

    recommended_strategy: RoutingStrategy
    recommended_model_id: str | None = Field(default=None, min_length=1, max_length=64)
    rationale: str = Field(min_length=1, max_length=256)


class AdvisorState(TypedDict, total=False):
    task_type: str
    estimated_input_tokens: int
    max_output_tokens: int
    requires_tools: bool
    requires_json_mode: bool
    current_strategy: str
    eligible_candidates: list[dict[str, Any]]
    complexity: Literal["simple", "moderate", "complex"]
    recommended_strategy: str
    recommended_model_id: str | None
    rationale: str
    validated_model_id: str | None
    validation_status: Literal["approved", "rejected_fallback"]
    steps_executed: int


@dataclass(frozen=True)
class AdvisorOutcome:
    selected_model_id: uuid.UUID
    used_agent: bool
    validation_status: str
    note: str
    overhead_ms: float


def _classify_request(state: AdvisorState) -> AdvisorState:
    input_tokens = int(state.get("estimated_input_tokens") or 0)
    task_type = str(state.get("task_type") or "general").lower()
    requires_tools = bool(state.get("requires_tools"))
    requires_json = bool(state.get("requires_json_mode"))
    if (
        requires_tools
        or input_tokens >= 2000
        or task_type in {"reasoning", "analysis", "code_architecture", "multi_step"}
    ):
        complexity: Literal["simple", "moderate", "complex"] = "complex"
    elif requires_json or input_tokens >= 400 or task_type in {"code", "summarization"}:
        complexity = "moderate"
    else:
        complexity = "simple"
    return {
        "complexity": complexity,
        "steps_executed": int(state.get("steps_executed") or 0) + 1,
    }


def _collect_candidate_context(state: AdvisorState) -> AdvisorState:
    # Keep strictly safe metadata; prompts/credentials never enter advisor state.
    candidates = state.get("eligible_candidates") or []
    sanitized = [
        {
            "model_id": str(c.get("model_id", "")),
            "model_name": str(c.get("model_name", "")),
            "score": float(c.get("score", 0.0)),
            "quality_norm": float(c.get("quality_norm", 0.5)),
            "cost_norm": float(c.get("cost_norm", 0.5)),
            "latency_norm": float(c.get("latency_norm", 0.5)),
            "confidence": float(c.get("confidence", 0.0)),
        }
        for c in candidates
    ]
    return {
        "eligible_candidates": sanitized,
        "steps_executed": int(state.get("steps_executed") or 0) + 1,
    }


def _recommend_strategy(state: AdvisorState) -> AdvisorState:
    complexity = state.get("complexity", "simple")
    current = str(state.get("current_strategy") or "balanced")
    if complexity == "complex":
        strategy = "quality_first"
    elif complexity == "simple" and current == "balanced":
        strategy = "cheapest"
    else:
        strategy = current
    return {
        "recommended_strategy": strategy,
        "steps_executed": int(state.get("steps_executed") or 0) + 1,
    }


def _recommend_model(state: AdvisorState) -> AdvisorState:
    candidates = state.get("eligible_candidates") or []
    strategy = state.get("recommended_strategy", "balanced")
    if not candidates:
        return {
            "recommended_model_id": None,
            "rationale": "no_eligible_candidates",
            "steps_executed": int(state.get("steps_executed") or 0) + 1,
        }

    if strategy == "quality_first":
        best = max(
            candidates,
            key=lambda c: (float(c["quality_norm"]), float(c["score"]), str(c["model_name"])),
        )
        rationale = "complex_task_favors_quality"
    elif strategy == "cheapest":
        best = min(
            candidates,
            key=lambda c: (float(c["cost_norm"]), -float(c["score"]), str(c["model_name"])),
        )
        rationale = "simple_task_favors_lower_cost"
    elif strategy == "fastest":
        best = min(
            candidates,
            key=lambda c: (float(c["latency_norm"]), -float(c["score"]), str(c["model_name"])),
        )
        rationale = "favors_lower_latency"
    else:
        best = max(
            candidates,
            key=lambda c: (float(c["score"]), str(c["model_name"])),
        )
        rationale = "matches_deterministic_balanced_score"

    return {
        "recommended_model_id": str(best["model_id"]),
        "rationale": rationale,
        "steps_executed": int(state.get("steps_executed") or 0) + 1,
    }


def _validate_recommendation(state: AdvisorState) -> AdvisorState:
    allowed = {str(c.get("model_id", "")) for c in (state.get("eligible_candidates") or [])}
    proposed = state.get("recommended_model_id")
    if proposed and proposed in allowed:
        return {
            "validated_model_id": proposed,
            "validation_status": "approved",
            "steps_executed": int(state.get("steps_executed") or 0) + 1,
        }
    return {
        "validated_model_id": None,
        "validation_status": "rejected_fallback",
        "steps_executed": int(state.get("steps_executed") or 0) + 1,
    }


def build_routing_advisor_graph() -> Any:
    """Compile the bounded LangGraph routing advisor state graph."""
    graph: StateGraph[AdvisorState] = StateGraph(AdvisorState)
    graph.add_node("classify_request", _classify_request)
    graph.add_node("collect_candidate_context", _collect_candidate_context)
    graph.add_node("recommend_strategy", _recommend_strategy)
    graph.add_node("recommend_model", _recommend_model)
    graph.add_node("validate_recommendation", _validate_recommendation)

    graph.add_edge(START, "classify_request")
    graph.add_edge("classify_request", "collect_candidate_context")
    graph.add_edge("collect_candidate_context", "recommend_strategy")
    graph.add_edge("recommend_strategy", "recommend_model")
    graph.add_edge("recommend_model", "validate_recommendation")
    graph.add_edge("validate_recommendation", END)
    return graph.compile()


_COMPILED_GRAPH: Any | None = None


def _get_graph() -> Any:
    global _COMPILED_GRAPH
    if _COMPILED_GRAPH is None:
        _COMPILED_GRAPH = build_routing_advisor_graph()
    return _COMPILED_GRAPH


async def run_routing_advisor(
    *,
    decision: RoutingDecision,
    task_type: str,
    estimated_input_tokens: int,
    max_output_tokens: int,
    requires_tools: bool,
    requires_json_mode: bool,
    timeout_seconds: float = 2.0,
    max_steps: int = 6,
    graph_override: Any | None = None,
) -> AdvisorOutcome:
    """Run the bounded LangGraph advisor with strict validation and safe deterministic fallback."""
    start = time.perf_counter()
    initial_state: AdvisorState = {
        "task_type": task_type,
        "estimated_input_tokens": estimated_input_tokens,
        "max_output_tokens": max_output_tokens,
        "requires_tools": requires_tools,
        "requires_json_mode": requires_json_mode,
        "current_strategy": decision.strategy,
        "eligible_candidates": [
            {
                "model_id": item.model_id,
                "model_name": item.model_name,
                "score": item.score,
                "quality_norm": item.quality_norm,
                "cost_norm": item.cost_norm,
                "latency_norm": item.latency_norm,
                "confidence": item.confidence,
            }
            for item in decision.scored_candidates
        ],
        "steps_executed": 0,
    }

    graph = graph_override if graph_override is not None else _get_graph()
    try:
        result: dict[str, Any] = await asyncio.wait_for(
            graph.ainvoke(initial_state, config={"recursion_limit": max(2, max_steps)}),
            timeout=timeout_seconds,
        )
    except TimeoutError:
        return AdvisorOutcome(
            selected_model_id=decision.selected_model_id,
            used_agent=False,
            validation_status="timeout_fallback",
            note="agent_timeout_fallback_to_deterministic",
            overhead_ms=round((time.perf_counter() - start) * 1000.0, 3),
        )
    except Exception:
        return AdvisorOutcome(
            selected_model_id=decision.selected_model_id,
            used_agent=False,
            validation_status="error_fallback",
            note="agent_error_fallback_to_deterministic",
            overhead_ms=round((time.perf_counter() - start) * 1000.0, 3),
        )

    overhead_ms = round((time.perf_counter() - start) * 1000.0, 3)

    try:
        parsed = AdvisorRecommendation(
            recommended_strategy=result.get("recommended_strategy", decision.strategy),
            recommended_model_id=result.get("validated_model_id")
            or result.get("recommended_model_id"),
            rationale=str(result.get("rationale") or "unspecified")[:256],
        )
    except Exception:
        return AdvisorOutcome(
            selected_model_id=decision.selected_model_id,
            used_agent=False,
            validation_status="invalid_output_fallback",
            note="agent_schema_validation_failed",
            overhead_ms=overhead_ms,
        )

    validated_id = validate_recommended_model(parsed.recommended_model_id, decision)
    if validated_id is None:
        return AdvisorOutcome(
            selected_model_id=decision.selected_model_id,
            used_agent=False,
            validation_status="ineligible_fallback",
            note="agent_proposed_ineligible_model",
            overhead_ms=overhead_ms,
        )

    return AdvisorOutcome(
        selected_model_id=validated_id,
        used_agent=True,
        validation_status="approved",
        note=parsed.rationale,
        overhead_ms=overhead_ms,
    )
