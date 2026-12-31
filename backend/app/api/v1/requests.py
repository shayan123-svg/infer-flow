"""Tenant-scoped request history endpoints with attempts, usage, and routing explanation."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_role
from app.core.errors import InferFlowError
from app.database.repositories import TenantRepository
from app.database.session import get_db_session

router = APIRouter(prefix="/requests", tags=["requests"])


class AttemptResponse(BaseModel):
    id: uuid.UUID
    model_id: uuid.UUID | None
    attempt_number: int
    status: str
    provider_request_id: str | None
    provider_latency_ms: float | None
    error_code: str | None
    created_at: datetime
    completed_at: datetime | None


class UsageResponse(BaseModel):
    id: uuid.UUID
    input_tokens: int | None
    output_tokens: int | None
    total_tokens: int | None
    usage_source: str
    estimated_cost: Decimal | None
    actual_cost: Decimal | None
    currency: str
    pricing_snapshot: dict[str, Any]


class InferenceRequestSummary(BaseModel):
    id: uuid.UUID
    request_id: str
    status: str
    task_type: str | None
    policy_version: int | None
    selected_model_id: uuid.UUID | None
    cache_status: str
    gateway_latency_ms: float | None
    provider_latency_ms: float | None
    error_code: str | None
    used_agent: bool
    created_at: datetime
    completed_at: datetime | None


class InferenceRequestDetail(InferenceRequestSummary):
    routing_explanation: dict[str, Any] | None
    attempts: list[AttemptResponse]
    usage_records: list[UsageResponse]


@router.get("", response_model=list[InferenceRequestSummary])
async def list_requests(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[InferenceRequestSummary]:
    repo = TenantRepository(session, current_user.organization_id)
    records = await repo.list_inference_requests(
        limit=limit,
        offset=offset,
        status_filter=status_filter,
    )
    return [
        InferenceRequestSummary(
            id=r.id,
            request_id=r.request_id,
            status=r.status,
            task_type=r.task_type,
            policy_version=r.policy_version,
            selected_model_id=r.selected_model_id,
            cache_status=r.cache_status,
            gateway_latency_ms=r.gateway_latency_ms,
            provider_latency_ms=r.provider_latency_ms,
            error_code=r.error_code,
            used_agent=r.used_agent,
            created_at=r.created_at,
            completed_at=r.completed_at,
        )
        for r in records
    ]


@router.get("/{record_id}", response_model=InferenceRequestDetail)
async def get_request_detail(
    record_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> InferenceRequestDetail:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_inference_request(record_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="inference_request_not_found",
            message="Inference request not found.",
        )
    attempts = await repo.list_attempts_for_request(record.id)
    usages = await repo.list_usage_for_request(record.id)
    return InferenceRequestDetail(
        id=record.id,
        request_id=record.request_id,
        status=record.status,
        task_type=record.task_type,
        policy_version=record.policy_version,
        selected_model_id=record.selected_model_id,
        cache_status=record.cache_status,
        gateway_latency_ms=record.gateway_latency_ms,
        provider_latency_ms=record.provider_latency_ms,
        error_code=record.error_code,
        used_agent=record.used_agent,
        created_at=record.created_at,
        completed_at=record.completed_at,
        routing_explanation=record.routing_explanation,
        attempts=[
            AttemptResponse(
                id=a.id,
                model_id=a.model_id,
                attempt_number=a.attempt_number,
                status=a.status,
                provider_request_id=a.provider_request_id,
                provider_latency_ms=a.provider_latency_ms,
                error_code=a.error_code,
                created_at=a.created_at,
                completed_at=a.completed_at,
            )
            for a in attempts
        ],
        usage_records=[
            UsageResponse(
                id=u.id,
                input_tokens=u.input_tokens,
                output_tokens=u.output_tokens,
                total_tokens=u.total_tokens,
                usage_source=u.usage_source,
                estimated_cost=u.estimated_cost,
                actual_cost=u.actual_cost,
                currency=u.currency,
                pricing_snapshot=dict(u.pricing_snapshot or {}),
            )
            for u in usages
        ],
    )
