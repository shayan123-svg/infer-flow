"""Tenant-scoped analytics overview endpoint."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_role
from app.database.models import InferenceRequest, UsageRecord
from app.database.session import get_db_session

router = APIRouter(prefix="/analytics", tags=["analytics"])


class UsageBySource(BaseModel):
    usage_source: str
    total_tokens: int
    estimated_cost_usd: Decimal


class AnalyticsOverviewResponse(BaseModel):
    window_hours: int
    total_requests: int
    completed_requests: int
    failed_requests: int
    exact_cache_hits: int
    semantic_cache_hits: int
    avg_gateway_latency_ms: float | None
    avg_provider_latency_ms: float | None
    total_tokens: int
    total_estimated_cost_usd: Decimal
    usage_by_source: list[UsageBySource]


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def analytics_overview(
    window_hours: int = Query(default=24, ge=1, le=2160),
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> AnalyticsOverviewResponse:
    since = datetime.now(tz=UTC) - timedelta(hours=window_hours)
    org_id = current_user.organization_id

    req_rows = (
        await session.execute(
            select(
                InferenceRequest.status,
                InferenceRequest.cache_status,
                InferenceRequest.gateway_latency_ms,
                InferenceRequest.provider_latency_ms,
            ).where(
                InferenceRequest.organization_id == org_id,
                InferenceRequest.created_at >= since,
            )
        )
    ).all()

    total_requests = len(req_rows)
    completed = sum(1 for r in req_rows if r.status == "completed")
    failed = sum(1 for r in req_rows if r.status == "failed")
    exact_hits = sum(1 for r in req_rows if r.cache_status == "exact_hit")
    semantic_hits = sum(1 for r in req_rows if r.cache_status == "semantic_hit")
    gw_lats = [float(r.gateway_latency_ms) for r in req_rows if r.gateway_latency_ms is not None]
    prov_lats = [
        float(r.provider_latency_ms) for r in req_rows if r.provider_latency_ms is not None
    ]

    usage_rows = (
        await session.execute(
            select(
                UsageRecord.usage_source,
                func.coalesce(func.sum(UsageRecord.total_tokens), 0).label("tokens"),
                func.coalesce(func.sum(UsageRecord.estimated_cost), Decimal("0")).label("cost"),
            )
            .where(
                UsageRecord.organization_id == org_id,
                UsageRecord.created_at >= since,
            )
            .group_by(UsageRecord.usage_source)
            .order_by(UsageRecord.usage_source.asc())
        )
    ).all()

    by_source = [
        UsageBySource(
            usage_source=str(row.usage_source),
            total_tokens=int(row.tokens or 0),
            estimated_cost_usd=Decimal(str(row.cost or 0)),
        )
        for row in usage_rows
    ]
    total_tokens = sum(item.total_tokens for item in by_source)
    total_cost = sum((item.estimated_cost_usd for item in by_source), Decimal("0"))

    return AnalyticsOverviewResponse(
        window_hours=window_hours,
        total_requests=total_requests,
        completed_requests=completed,
        failed_requests=failed,
        exact_cache_hits=exact_hits,
        semantic_cache_hits=semantic_hits,
        avg_gateway_latency_ms=round(sum(gw_lats) / len(gw_lats), 3) if gw_lats else None,
        avg_provider_latency_ms=round(sum(prov_lats) / len(prov_lats), 3) if prov_lats else None,
        total_tokens=total_tokens,
        total_estimated_cost_usd=total_cost,
        usage_by_source=by_source,
    )
