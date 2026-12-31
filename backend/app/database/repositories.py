"""Tenant-scoped SQLAlchemy repositories preventing cross-tenant access."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    APIKey,
    AuditLog,
    BenchmarkResult,
    BenchmarkRun,
    InferenceAttempt,
    InferenceRequest,
    ModelRecord,
    Provider,
    RoutingPolicy,
    UsageRecord,
)


class TenantRepository:
    """All queries explicitly require organization_id to enforce tenant isolation."""

    def __init__(self, session: AsyncSession, organization_id: uuid.UUID) -> None:
        self.session = session
        self.organization_id = organization_id

    async def list_providers(self, *, enabled_only: bool = False) -> Sequence[Provider]:
        stmt = select(Provider).where(Provider.organization_id == self.organization_id)
        if enabled_only:
            stmt = stmt.where(Provider.enabled.is_(True))
        stmt = stmt.order_by(Provider.created_at.desc())
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def get_provider(self, provider_id: uuid.UUID) -> Provider | None:
        stmt = select(Provider).where(
            Provider.id == provider_id,
            Provider.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_models(
        self,
        *,
        enabled_only: bool = False,
        provider_id: uuid.UUID | None = None,
    ) -> Sequence[ModelRecord]:
        stmt = select(ModelRecord).where(ModelRecord.organization_id == self.organization_id)
        if enabled_only:
            stmt = stmt.where(ModelRecord.enabled.is_(True))
        if provider_id is not None:
            stmt = stmt.where(ModelRecord.provider_id == provider_id)
        stmt = stmt.order_by(ModelRecord.created_at.desc())
        return (await self.session.execute(stmt)).scalars().all()

    async def get_model(self, model_id: uuid.UUID) -> ModelRecord | None:
        stmt = select(ModelRecord).where(
            ModelRecord.id == model_id,
            ModelRecord.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_api_keys(self) -> Sequence[APIKey]:
        stmt = (
            select(APIKey)
            .where(APIKey.organization_id == self.organization_id)
            .order_by(APIKey.created_at.desc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_api_key(self, key_id: uuid.UUID) -> APIKey | None:
        stmt = select(APIKey).where(
            APIKey.id == key_id,
            APIKey.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_routing_policies(self, *, active_only: bool = False) -> Sequence[RoutingPolicy]:
        stmt = select(RoutingPolicy).where(RoutingPolicy.organization_id == self.organization_id)
        if active_only:
            stmt = stmt.where(RoutingPolicy.is_active.is_(True))
        stmt = stmt.order_by(RoutingPolicy.name.asc(), RoutingPolicy.version.desc())
        return (await self.session.execute(stmt)).scalars().all()

    async def get_routing_policy(self, policy_id: uuid.UUID) -> RoutingPolicy | None:
        stmt = select(RoutingPolicy).where(
            RoutingPolicy.id == policy_id,
            RoutingPolicy.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def get_active_policy_by_name(self, name: str) -> RoutingPolicy | None:
        stmt = (
            select(RoutingPolicy)
            .where(
                RoutingPolicy.organization_id == self.organization_id,
                RoutingPolicy.name == name,
                RoutingPolicy.is_active.is_(True),
            )
            .order_by(RoutingPolicy.version.desc())
            .limit(1)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_inference_requests(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        status_filter: str | None = None,
    ) -> Sequence[InferenceRequest]:
        stmt = select(InferenceRequest).where(
            InferenceRequest.organization_id == self.organization_id
        )
        if status_filter:
            stmt = stmt.where(InferenceRequest.status == status_filter)
        stmt = stmt.order_by(InferenceRequest.created_at.desc()).limit(limit).offset(offset)
        return (await self.session.execute(stmt)).scalars().all()

    async def get_inference_request(self, req_id: uuid.UUID) -> InferenceRequest | None:
        stmt = select(InferenceRequest).where(
            InferenceRequest.id == req_id,
            InferenceRequest.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_attempts_for_request(self, req_id: uuid.UUID) -> Sequence[InferenceAttempt]:
        stmt = (
            select(InferenceAttempt)
            .where(
                InferenceAttempt.inference_request_id == req_id,
                InferenceAttempt.organization_id == self.organization_id,
            )
            .order_by(InferenceAttempt.attempt_number.asc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_usage_for_request(self, req_id: uuid.UUID) -> Sequence[UsageRecord]:
        stmt = (
            select(UsageRecord)
            .where(
                UsageRecord.inference_request_id == req_id,
                UsageRecord.organization_id == self.organization_id,
            )
            .order_by(UsageRecord.created_at.asc())
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def list_audit_logs(
        self,
        *,
        limit: int = 50,
        offset: int = 0,
        action: str | None = None,
    ) -> Sequence[AuditLog]:
        stmt = select(AuditLog).where(AuditLog.organization_id == self.organization_id)
        if action:
            stmt = stmt.where(AuditLog.action == action)
        stmt = stmt.order_by(AuditLog.created_at.desc()).limit(limit).offset(offset)
        return (await self.session.execute(stmt)).scalars().all()

    async def list_benchmark_runs(self, *, limit: int = 50) -> Sequence[BenchmarkRun]:
        stmt = (
            select(BenchmarkRun)
            .where(BenchmarkRun.organization_id == self.organization_id)
            .order_by(BenchmarkRun.created_at.desc())
            .limit(limit)
        )
        return (await self.session.execute(stmt)).scalars().all()

    async def get_benchmark_run(self, run_id: uuid.UUID) -> BenchmarkRun | None:
        stmt = select(BenchmarkRun).where(
            BenchmarkRun.id == run_id,
            BenchmarkRun.organization_id == self.organization_id,
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def list_benchmark_results(self, run_id: uuid.UUID) -> Sequence[BenchmarkResult]:
        stmt = (
            select(BenchmarkResult)
            .where(
                BenchmarkResult.benchmark_run_id == run_id,
                BenchmarkResult.organization_id == self.organization_id,
            )
            .order_by(BenchmarkResult.case_id.asc())
        )
        return (await self.session.execute(stmt)).scalars().all()
