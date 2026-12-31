"""Reproducible benchmark suite execution and persistence."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import BenchmarkResult, BenchmarkRun, ModelRecord, Provider
from app.services.agents.evaluation import evaluate_routing_suite
from app.services.providers.health import ModelHealthTracker
from app.services.routing.types import CandidateModel, RoutingPolicyConfig, RoutingStrategy


async def execute_benchmark_run(
    session: AsyncSession,
    *,
    run_id: uuid.UUID,
    organization_id: uuid.UUID,
    health_tracker: ModelHealthTracker | None = None,
) -> BenchmarkRun:
    """Execute a persisted BenchmarkRun using synthetic fixtures and store reproducible results."""
    run = (
        await session.execute(
            select(BenchmarkRun).where(
                BenchmarkRun.id == run_id,
                BenchmarkRun.organization_id == organization_id,
            )
        )
    ).scalar_one_or_none()
    if run is None:
        raise ValueError(f"BenchmarkRun {run_id} not found for organization {organization_id}.")

    run.status = "running"
    run.started_at = datetime.now(tz=UTC)
    await session.flush()

    tracker = health_tracker or ModelHealthTracker()
    try:
        models = (
            (
                await session.execute(
                    select(ModelRecord).where(ModelRecord.organization_id == organization_id)
                )
            )
            .scalars()
            .all()
        )
        providers = (
            (
                await session.execute(
                    select(Provider).where(Provider.organization_id == organization_id)
                )
            )
            .scalars()
            .all()
        )
        providers_by_id = {p.id: p for p in providers}
        candidates: list[CandidateModel] = []
        for m in models:
            p = providers_by_id.get(m.provider_id)
            if p is None:
                continue
            candidates.append(
                CandidateModel(
                    model_id=m.id,
                    provider_id=p.id,
                    provider_type=p.provider_type,
                    provider_display_name=p.display_name,
                    provider_region=p.region,
                    provider_enabled=p.enabled,
                    provider_model_name=m.provider_model_name,
                    display_name=m.display_name,
                    model_family=m.model_family,
                    capabilities=dict(m.capabilities or {}),
                    context_window=m.context_window,
                    max_output_tokens=m.max_output_tokens,
                    input_price_per_1m=m.input_price_per_1m,
                    output_price_per_1m=m.output_price_per_1m,
                    currency=m.currency,
                    pricing_source=m.pricing_source,
                    pricing_verified=m.pricing_verified,
                    quality_score=float(m.quality_score) if m.quality_score is not None else None,
                    enabled=m.enabled,
                    observation=tracker.get_observation(m.id),
                )
            )

        config_dict: dict[str, Any] = dict(run.configuration or {})
        policy_cfg = RoutingPolicyConfig.model_validate(config_dict.get("policy_config") or {})
        include_agent = bool(config_dict.get("include_agent_comparison", False))
        strategy = cast(RoutingStrategy, run.strategy)

        summary = await evaluate_routing_suite(
            candidates=candidates,
            strategy=strategy,
            policy_config=policy_cfg,
            include_agent_comparison=include_agent,
        )

        for case_res in summary["cases"]:
            selected_id_raw = case_res.get("selected_model_id")
            model_uuid = uuid.UUID(selected_id_raw) if selected_id_raw else None
            est_cost_raw = case_res.get("estimated_cost_usd")
            session.add(
                BenchmarkResult(
                    benchmark_run_id=run.id,
                    organization_id=organization_id,
                    model_id=model_uuid,
                    case_id=str(case_res["case_id"]),
                    status=str(case_res["status"]),
                    routing_valid=bool(case_res["routing_valid"]),
                    selected_model_name=case_res.get("selected_model_name"),
                    latency_ms=case_res.get("deterministic_latency_ms"),
                    estimated_cost=(
                        Decimal(str(est_cost_raw)) if est_cost_raw is not None else None
                    ),
                    quality_score=case_res.get("quality_norm"),
                    metadata_json={
                        k: v
                        for k, v in case_res.items()
                        if k
                        not in {
                            "case_id",
                            "status",
                            "routing_valid",
                            "selected_model_id",
                            "selected_model_name",
                            "deterministic_latency_ms",
                            "estimated_cost_usd",
                            "quality_norm",
                        }
                    },
                )
            )

        run.sample_count = int(summary["sample_count"])
        run.summary = {k: v for k, v in summary.items() if k != "cases"}
        run.status = "completed"
        run.completed_at = datetime.now(tz=UTC)
    except Exception as exc:
        run.status = "failed"
        run.error_code = type(exc).__name__
        run.completed_at = datetime.now(tz=UTC)

    await session.commit()
    await session.refresh(run)
    return run
