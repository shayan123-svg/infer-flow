"""Tenant-scoped model registry endpoints with explicit capabilities and pricing."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_role
from app.core.errors import InferFlowError
from app.database.models import ModelRecord
from app.database.repositories import TenantRepository
from app.database.session import get_db_session
from app.services.audit import record_audit_event

router = APIRouter(prefix="/models", tags=["models"])


class ModelCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_id: uuid.UUID
    provider_model_name: str = Field(min_length=1, max_length=200)
    display_name: str = Field(min_length=1, max_length=200)
    model_family: str = Field(default="unknown", min_length=1, max_length=128)
    capabilities: dict[str, Any] = Field(default_factory=dict)
    context_window: int | None = Field(default=None, gt=0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    input_price_per_1m: Decimal | None = Field(default=None, ge=Decimal("0"))
    output_price_per_1m: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str = Field(default="USD", min_length=3, max_length=8)
    pricing_source: str | None = Field(default=None, max_length=255)
    pricing_verified: bool = False
    pricing_effective_at: datetime | None = None
    quality_score: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    enabled: bool = True


class ModelUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    model_family: str | None = Field(default=None, min_length=1, max_length=128)
    capabilities: dict[str, Any] | None = None
    context_window: int | None = Field(default=None, gt=0)
    max_output_tokens: int | None = Field(default=None, gt=0)
    input_price_per_1m: Decimal | None = Field(default=None, ge=Decimal("0"))
    output_price_per_1m: Decimal | None = Field(default=None, ge=Decimal("0"))
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    pricing_source: str | None = Field(default=None, max_length=255)
    pricing_verified: bool | None = None
    pricing_effective_at: datetime | None = None
    quality_score: Decimal | None = Field(default=None, ge=Decimal("0"), le=Decimal("1"))
    enabled: bool | None = None


class ModelResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    provider_id: uuid.UUID
    provider_model_name: str
    display_name: str
    model_family: str
    capabilities: dict[str, Any]
    context_window: int | None
    max_output_tokens: int | None
    input_price_per_1m: Decimal | None
    output_price_per_1m: Decimal | None
    currency: str
    pricing_source: str | None
    pricing_verified: bool
    pricing_effective_at: datetime | None
    quality_score: Decimal | None
    enabled: bool
    created_at: datetime
    updated_at: datetime


def _to_response(record: ModelRecord) -> ModelResponse:
    return ModelResponse(
        id=record.id,
        organization_id=record.organization_id,
        provider_id=record.provider_id,
        provider_model_name=record.provider_model_name,
        display_name=record.display_name,
        model_family=record.model_family,
        capabilities=dict(record.capabilities or {}),
        context_window=record.context_window,
        max_output_tokens=record.max_output_tokens,
        input_price_per_1m=record.input_price_per_1m,
        output_price_per_1m=record.output_price_per_1m,
        currency=record.currency,
        pricing_source=record.pricing_source,
        pricing_verified=record.pricing_verified,
        pricing_effective_at=record.pricing_effective_at,
        quality_score=record.quality_score,
        enabled=record.enabled,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("", response_model=list[ModelResponse])
async def list_models(
    provider_id: uuid.UUID | None = Query(default=None),
    enabled_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[ModelResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    records = await repo.list_models(enabled_only=enabled_only, provider_id=provider_id)
    return [_to_response(record) for record in records]


@router.get("/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> ModelResponse:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_model(model_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="model_not_found",
            message="Model not found.",
        )
    return _to_response(record)


@router.post("", response_model=ModelResponse, status_code=status.HTTP_201_CREATED)
async def create_model(
    payload: ModelCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> ModelResponse:
    repo = TenantRepository(session, current_user.organization_id)
    provider = await repo.get_provider(payload.provider_id)
    if provider is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="provider_not_found",
            message="Provider not found in this organization.",
        )

    record = ModelRecord(
        organization_id=current_user.organization_id,
        provider_id=provider.id,
        provider_model_name=payload.provider_model_name.strip(),
        display_name=payload.display_name.strip(),
        model_family=payload.model_family.strip(),
        capabilities=payload.capabilities,
        context_window=payload.context_window,
        max_output_tokens=payload.max_output_tokens,
        input_price_per_1m=payload.input_price_per_1m,
        output_price_per_1m=payload.output_price_per_1m,
        currency=payload.currency.upper(),
        pricing_source=payload.pricing_source,
        pricing_verified=payload.pricing_verified,
        pricing_effective_at=payload.pricing_effective_at,
        quality_score=payload.quality_score,
        enabled=payload.enabled,
    )
    session.add(record)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise InferFlowError(
            status_code=status.HTTP_409_CONFLICT,
            code="model_already_exists",
            message="A model with this provider_model_name already exists for this provider.",
        ) from exc

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="model.create",
        target_type="model",
        target_id=str(record.id),
        metadata={"provider_id": str(provider.id), "model_name": record.provider_model_name},
    )
    await session.commit()
    await session.refresh(record)
    return _to_response(record)


@router.patch("/{model_id}", response_model=ModelResponse)
async def update_model(
    model_id: uuid.UUID,
    payload: ModelUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> ModelResponse:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_model(model_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="model_not_found",
            message="Model not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "currency" and isinstance(value, str):
            value = value.upper()
        elif isinstance(value, str) and field in {"display_name", "model_family"}:
            value = value.strip()
        setattr(record, field, value)

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="model.update",
        target_type="model",
        target_id=str(record.id),
        metadata={"updated_fields": sorted(updates.keys())},
    )
    await session.commit()
    await session.refresh(record)
    return _to_response(record)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(
    model_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_model(model_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="model_not_found",
            message="Model not found.",
        )
    await session.delete(record)
    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="model.delete",
        target_type="model",
        target_id=str(model_id),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
