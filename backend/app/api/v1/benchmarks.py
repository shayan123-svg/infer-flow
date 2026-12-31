"""Benchmark suite API endpoints (enqueue to worker or execute inline)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any, cast

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_app_settings, get_redis_client, require_role
from app.core.config import Settings
from app.core.errors import InferFlowError
from app.database.models import BenchmarkRun
from app.database.repositories import TenantRepository
from app.database.session import get_db_session
from app.services.audit import record_audit_event
from app.services.benchmarks.runner import execute_benchmark_run
from app.services.providers.health import ModelHealthTracker
from app.services.routing.types import RoutingPolicyConfig, RoutingStrategy

router = APIRouter(prefix="/benchmarks", tags=["benchmarks"])


class BenchmarkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    strategy: RoutingStrategy = "balanced"
    policy_config: RoutingPolicyConfig = Field(default_factory=RoutingPolicyConfig)
    include_agent_comparison: bool = False
    run_async: bool = False


class BenchmarkResultResponse(BaseModel):
    id: uuid.UUID
    case_id: str
    status: str
    routing_valid: bool
    selected_model_name: str | None
    latency_ms: float | None
    estimated_cost: Decimal | None
    quality_score: float | None
    metadata_json: dict[str, Any]


class BenchmarkRunResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    suite_version: str
    strategy: str
    status: str
    sample_count: int
    summary: dict[str, Any] | None
    error_code: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class BenchmarkRunDetailResponse(BenchmarkRunResponse):
    results: list[BenchmarkResultResponse]


def _to_run_response(run: BenchmarkRun) -> BenchmarkRunResponse:
    return BenchmarkRunResponse(
        id=run.id,
        organization_id=run.organization_id,
        name=run.name,
        suite_version=run.suite_version,
        strategy=run.strategy,
        status=run.status,
        sample_count=run.sample_count,
        summary=run.summary,
        error_code=run.error_code,
        started_at=run.started_at,
        completed_at=run.completed_at,
        created_at=run.created_at,
    )


@router.get("", response_model=list[BenchmarkRunResponse])
async def list_benchmarks(
    limit: int = Query(default=50, ge=1, le=200),
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[BenchmarkRunResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    runs = await repo.list_benchmark_runs(limit=limit)
    return [_to_run_response(r) for r in runs]


@router.get("/{run_id}", response_model=BenchmarkRunDetailResponse)
async def get_benchmark_detail(
    run_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> BenchmarkRunDetailResponse:
    repo = TenantRepository(session, current_user.organization_id)
    run = await repo.get_benchmark_run(run_id)
    if run is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="benchmark_not_found",
            message="Benchmark run not found.",
        )
    results = await repo.list_benchmark_results(run.id)
    return BenchmarkRunDetailResponse(
        **_to_run_response(run).model_dump(),
        results=[
            BenchmarkResultResponse(
                id=res.id,
                case_id=res.case_id,
                status=res.status,
                routing_valid=res.routing_valid,
                selected_model_name=res.selected_model_name,
                latency_ms=res.latency_ms,
                estimated_cost=res.estimated_cost,
                quality_score=res.quality_score,
                metadata_json=dict(res.metadata_json or {}),
            )
            for res in results
        ],
    )


@router.post("", response_model=BenchmarkRunResponse, status_code=status.HTTP_201_CREATED)
async def create_benchmark(
    payload: BenchmarkCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_role("developer")),
    settings: Settings = Depends(get_app_settings),
    redis_client: Redis | None = Depends(get_redis_client),
    session: AsyncSession = Depends(get_db_session),
) -> BenchmarkRunResponse:
    run = BenchmarkRun(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        suite_version="v1",
        strategy=payload.strategy,
        status="pending",
        configuration={
            "policy_config": payload.policy_config.model_dump(),
            "include_agent_comparison": payload.include_agent_comparison,
        },
    )
    session.add(run)
    await session.flush()
    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="benchmark.create",
        target_type="benchmark_run",
        target_id=str(run.id),
        metadata={"strategy": run.strategy, "run_async": payload.run_async},
    )
    await session.commit()

    if payload.run_async:
        if redis_client is None:
            raise InferFlowError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="worker_queue_unavailable",
                message="Redis queue is unavailable for async benchmark execution.",
                retryable=True,
            )
        job = json.dumps(
            {
                "job_type": "benchmark_run",
                "run_id": str(run.id),
                "organization_id": str(current_user.organization_id),
            }
        )
        await redis_client.rpush(settings.worker_queue_name, job)
        await session.refresh(run)
        return _to_run_response(run)

    health_tracker = cast(
        ModelHealthTracker | None, getattr(request.app.state, "health_tracker", None)
    )
    completed = await execute_benchmark_run(
        session,
        run_id=run.id,
        organization_id=current_user.organization_id,
        health_tracker=health_tracker,
    )
    return _to_run_response(completed)
