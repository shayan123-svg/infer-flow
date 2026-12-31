"""Versioned synthetic evaluation dataset comparing deterministic vs agent-assisted routing."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from app.services.agents.routing_advisor import run_routing_advisor
from app.services.routing.engine import route_request
from app.services.routing.types import (
    CandidateModel,
    RoutingPolicyConfig,
    RoutingRequestContext,
    RoutingStrategy,
)


@dataclass(frozen=True)
class EvaluationCase:
    case_id: str
    task_type: str
    estimated_input_tokens: int
    max_output_tokens: int
    requires_tools: bool = False
    requires_json_mode: bool = False
    requires_vision: bool = False
    require_local_only: bool = False
    max_cost_usd: float | None = None


DEFAULT_EVAL_SUITE_VERSION = "v1"

DEFAULT_EVAL_CASES: tuple[EvaluationCase, ...] = (
    EvaluationCase(
        case_id="simple-faq-1",
        task_type="general",
        estimated_input_tokens=80,
        max_output_tokens=150,
    ),
    EvaluationCase(
        case_id="code-json-1",
        task_type="code",
        estimated_input_tokens=600,
        max_output_tokens=512,
        requires_json_mode=True,
    ),
    EvaluationCase(
        case_id="reasoning-complex-1",
        task_type="reasoning",
        estimated_input_tokens=2400,
        max_output_tokens=1024,
    ),
    EvaluationCase(
        case_id="tool-workflow-1",
        task_type="multi_step",
        estimated_input_tokens=1200,
        max_output_tokens=512,
        requires_tools=True,
    ),
    EvaluationCase(
        case_id="budget-capped-1",
        task_type="summarization",
        estimated_input_tokens=500,
        max_output_tokens=256,
        max_cost_usd=0.01,
    ),
)


async def evaluate_routing_suite(
    *,
    candidates: list[CandidateModel],
    strategy: RoutingStrategy,
    policy_config: RoutingPolicyConfig,
    cases: tuple[EvaluationCase, ...] = DEFAULT_EVAL_CASES,
    include_agent_comparison: bool = False,
) -> dict[str, Any]:
    """Run deterministic evaluation (and optional agent comparison) over synthetic fixtures."""
    results: list[dict[str, Any]] = []
    valid_count = 0
    total_cost = 0.0
    cost_samples = 0
    total_det_ms = 0.0
    total_agent_ms = 0.0
    agent_diff_count = 0

    for case in cases:
        req_ctx = RoutingRequestContext(
            task_type=case.task_type,
            estimated_input_tokens=case.estimated_input_tokens,
            max_output_tokens=case.max_output_tokens,
            requires_tools=case.requires_tools,
            requires_json_mode=case.requires_json_mode,
            requires_vision=case.requires_vision,
            require_local_only=case.require_local_only,
            max_cost_usd=case.max_cost_usd,
        )
        t0 = time.perf_counter()
        try:
            decision = route_request(
                candidates=candidates,
                request_context=req_ctx,
                strategy=strategy,
                policy_config=policy_config,
            )
            det_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            total_det_ms += det_ms
            valid_count += 1
            winner = decision.scored_candidates[0]
            if winner.estimated_cost_usd is not None:
                total_cost += winner.estimated_cost_usd
                cost_samples += 1

            entry: dict[str, Any] = {
                "case_id": case.case_id,
                "status": "completed",
                "routing_valid": True,
                "selected_model_id": str(decision.selected_model_id),
                "selected_model_name": decision.selected_model_name,
                "deterministic_latency_ms": det_ms,
                "estimated_cost_usd": winner.estimated_cost_usd,
                "quality_norm": winner.quality_norm,
            }

            if include_agent_comparison:
                outcome = await run_routing_advisor(
                    decision=decision,
                    task_type=case.task_type,
                    estimated_input_tokens=case.estimated_input_tokens,
                    max_output_tokens=case.max_output_tokens,
                    requires_tools=case.requires_tools,
                    requires_json_mode=case.requires_json_mode,
                )
                total_agent_ms += outcome.overhead_ms
                if outcome.selected_model_id != decision.selected_model_id:
                    agent_diff_count += 1
                entry["agent_selected_model_id"] = str(outcome.selected_model_id)
                entry["agent_used"] = outcome.used_agent
                entry["agent_status"] = outcome.validation_status
                entry["agent_overhead_ms"] = outcome.overhead_ms

            results.append(entry)
        except Exception as exc:
            det_ms = round((time.perf_counter() - t0) * 1000.0, 3)
            total_det_ms += det_ms
            results.append(
                {
                    "case_id": case.case_id,
                    "status": "skipped",
                    "routing_valid": False,
                    "error_code": getattr(exc, "code", type(exc).__name__),
                    "deterministic_latency_ms": det_ms,
                }
            )

    sample_count = len(cases)
    return {
        "suite_version": DEFAULT_EVAL_SUITE_VERSION,
        "strategy": strategy,
        "sample_count": sample_count,
        "valid_count": valid_count,
        "routing_validity_rate": round(valid_count / sample_count, 4) if sample_count else 0.0,
        "avg_deterministic_latency_ms": round(total_det_ms / sample_count, 3)
        if sample_count
        else 0.0,
        "total_estimated_cost_usd": round(total_cost, 8) if cost_samples else None,
        "agent_comparison_enabled": include_agent_comparison,
        "agent_divergences": agent_diff_count if include_agent_comparison else None,
        "avg_agent_overhead_ms": round(total_agent_ms / sample_count, 3)
        if include_agent_comparison and sample_count
        else None,
        "cases": results,
    }
