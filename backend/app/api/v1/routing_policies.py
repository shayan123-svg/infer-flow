"""Versioned routing policy endpoints with immutable history and rollback."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_role
from app.core.errors import InferFlowError
from app.database.models import RoutingPolicy
from app.database.repositories import TenantRepository
from app.database.session import get_db_session
from app.services.audit import record_audit_event
from app.services.routing.types import RoutingPolicyConfig, RoutingStrategy

router = APIRouter(prefix="/routing-policies", tags=["routing-policies"])


class RoutingPolicyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    strategy: RoutingStrategy = "balanced"
    configuration: RoutingPolicyConfig = Field(default_factory=RoutingPolicyConfig)
    is_active: bool = True


class RoutingPolicyUpdateRequest(BaseModel):
    """Creates a new immutable policy version rather than overwriting historical versions."""

    model_config = ConfigDict(extra="forbid")

    strategy: RoutingStrategy | None = None
    configuration: RoutingPolicyConfig | None = None
    is_active: bool | None = None


class RoutingPolicyResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    strategy: str
    configuration: dict[str, Any]
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


def _to_response(record: RoutingPolicy) -> RoutingPolicyResponse:
    return RoutingPolicyResponse(
        id=record.id,
        organization_id=record.organization_id,
        name=record.name,
        strategy=record.strategy,
        configuration=dict(record.configuration or {}),
        version=record.version,
        is_active=record.is_active,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


async def _next_version(session: AsyncSession, org_id: uuid.UUID, name: str) -> int:
    stmt = select(func.coalesce(func.max(RoutingPolicy.version), 0)).where(
        RoutingPolicy.organization_id == org_id,
        RoutingPolicy.name == name,
    )
    current_max = int((await session.execute(stmt)).scalar_one())
    return current_max + 1


@router.get("", response_model=list[RoutingPolicyResponse])
async def list_routing_policies(
    active_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[RoutingPolicyResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    records = await repo.list_routing_policies(active_only=active_only)
    return [_to_response(r) for r in records]


@router.get("/{policy_id}", response_model=RoutingPolicyResponse)
async def get_routing_policy(
    policy_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> RoutingPolicyResponse:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_routing_policy(policy_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="routing_policy_not_found",
            message="Routing policy not found.",
        )
    return _to_response(record)


@router.post("", response_model=RoutingPolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_routing_policy(
    payload: RoutingPolicyCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> RoutingPolicyResponse:
    name = payload.name.strip()
    next_ver = await _next_version(session, current_user.organization_id, name)
    if payload.is_active:
        await session.execute(
            update(RoutingPolicy)
            .where(
                RoutingPolicy.organization_id == current_user.organization_id,
                RoutingPolicy.name == name,
                RoutingPolicy.is_active.is_(True),
            )
            .values(is_active=False)
        )

    record = RoutingPolicy(
        organization_id=current_user.organization_id,
        name=name,
        strategy=payload.strategy,
        configuration=payload.configuration.model_dump(),
        version=next_ver,
        is_active=payload.is_active,
    )
    session.add(record)
    await session.flush()

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="routing_policy.create",
        target_type="routing_policy",
        target_id=str(record.id),
        metadata={"name": name, "strategy": record.strategy, "version": record.version},
    )
    await session.commit()
    await session.refresh(record)
    return _to_response(record)


@router.patch("/{policy_id}", response_model=RoutingPolicyResponse)
async def update_routing_policy(
    policy_id: uuid.UUID,
    payload: RoutingPolicyUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> RoutingPolicyResponse:
    repo = TenantRepository(session, current_user.organization_id)
    existing = await repo.get_routing_policy(policy_id)
    if existing is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="routing_policy_not_found",
            message="Routing policy not found.",
        )

    new_strategy = payload.strategy or existing.strategy
    new_config = (
        payload.configuration.model_dump()
        if payload.configuration is not None
        else dict(existing.configuration or {})
    )
    new_active = existing.is_active if payload.is_active is None else payload.is_active
    next_ver = await _next_version(session, current_user.organization_id, existing.name)

    if new_active:
        await session.execute(
            update(RoutingPolicy)
            .where(
                RoutingPolicy.organization_id == current_user.organization_id,
                RoutingPolicy.name == existing.name,
                RoutingPolicy.is_active.is_(True),
            )
            .values(is_active=False)
        )

    new_record = RoutingPolicy(
        organization_id=current_user.organization_id,
        name=existing.name,
        strategy=new_strategy,
        configuration=new_config,
        version=next_ver,
        is_active=new_active,
    )
    session.add(new_record)
    await session.flush()

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="routing_policy.update_version",
        target_type="routing_policy",
        target_id=str(new_record.id),
        metadata={
            "name": new_record.name,
            "previous_policy_id": str(existing.id),
            "version": new_record.version,
        },
    )
    await session.commit()
    await session.refresh(new_record)
    return _to_response(new_record)


@router.post("/{policy_id}/rollback", response_model=RoutingPolicyResponse)
async def rollback_routing_policy(
    policy_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> RoutingPolicyResponse:
    """Reactivate an older immutable policy version and deactivate the current active version."""
    repo = TenantRepository(session, current_user.organization_id)
    target = await repo.get_routing_policy(policy_id)
    if target is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="routing_policy_not_found",
            message="Routing policy not found.",
        )

    await session.execute(
        update(RoutingPolicy)
        .where(
            RoutingPolicy.organization_id == current_user.organization_id,
            RoutingPolicy.name == target.name,
            RoutingPolicy.is_active.is_(True),
        )
        .values(is_active=False)
    )
    target.is_active = True

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="routing_policy.rollback",
        target_type="routing_policy",
        target_id=str(target.id),
        metadata={"name": target.name, "version": target.version},
    )
    await session.commit()
    await session.refresh(target)
    return _to_response(target)
