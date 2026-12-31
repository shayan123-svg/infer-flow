"""API key lifecycle endpoints (create once, hash-only storage, rotate, revoke)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_app_settings, require_role
from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.security import SecurityConfigError, generate_api_key
from app.database.models import APIKey
from app.database.repositories import TenantRepository
from app.database.session import get_db_session
from app.services.audit import record_audit_event

router = APIRouter(prefix="/api-keys", tags=["api-keys"])

APIKeyScope = Literal["inference", "models:read", "requests:read", "analytics:read", "admin"]


def _default_scopes() -> list[APIKeyScope]:
    return ["inference"]


class APIKeyCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    scopes: list[APIKeyScope] = Field(default_factory=_default_scopes)
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)
    rate_limit_rpm: int | None = Field(default=None, ge=1, le=100_000)


class APIKeyResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    name: str
    key_prefix: str
    scopes: list[str]
    rate_limit_rpm: int | None
    expires_at: datetime | None
    last_used_at: datetime | None
    revoked_at: datetime | None
    created_at: datetime


class APIKeyCreatedResponse(APIKeyResponse):
    """Returned once on create or rotate; plaintext key is never stored or returned again."""

    key: str


def _to_response(record: APIKey) -> APIKeyResponse:
    return APIKeyResponse(
        id=record.id,
        organization_id=record.organization_id,
        name=record.name,
        key_prefix=record.key_prefix,
        scopes=list(record.scopes or []),
        rate_limit_rpm=record.rate_limit_rpm,
        expires_at=record.expires_at,
        last_used_at=record.last_used_at,
        revoked_at=record.revoked_at,
        created_at=record.created_at,
    )


@router.get("", response_model=list[APIKeyResponse])
async def list_api_keys(
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[APIKeyResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    records = await repo.list_api_keys()
    return [_to_response(record) for record in records]


@router.post("", response_model=APIKeyCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    payload: APIKeyCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("developer")),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> APIKeyCreatedResponse:
    if "admin" in payload.scopes and current_user.role not in {"owner", "admin"}:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="insufficient_role",
            message="Only owners and admins may create admin-scoped API keys.",
        )
    if not payload.scopes:
        raise InferFlowError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="empty_scopes",
            message="API key must specify at least one scope.",
        )
    try:
        plaintext, prefix, key_hash = generate_api_key(pepper=settings.effective_api_key_pepper())
    except SecurityConfigError as exc:
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="auth_not_configured",
            message=str(exc),
        ) from exc

    expires_at = (
        datetime.now(tz=UTC) + timedelta(days=payload.expires_in_days)
        if payload.expires_in_days is not None
        else None
    )
    record = APIKey(
        organization_id=current_user.organization_id,
        name=payload.name.strip(),
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=sorted(set(payload.scopes)),
        rate_limit_rpm=payload.rate_limit_rpm,
        created_by_user_id=current_user.user_id,
        expires_at=expires_at,
    )
    session.add(record)
    await session.flush()

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="api_key.create",
        target_type="api_key",
        target_id=str(record.id),
        metadata={"key_prefix": prefix, "scopes": record.scopes},
    )
    await session.commit()
    base = _to_response(record)
    return APIKeyCreatedResponse(**base.model_dump(), key=plaintext)


@router.post("/{key_id}/revoke", response_model=APIKeyResponse)
async def revoke_api_key(
    key_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("developer")),
    session: AsyncSession = Depends(get_db_session),
) -> APIKeyResponse:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_api_key(key_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="api_key_not_found",
            message="API key not found.",
        )
    if current_user.role == "developer" and record.created_by_user_id != current_user.user_id:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="insufficient_role",
            message="Developers may only revoke API keys they created.",
        )
    if record.revoked_at is None:
        record.revoked_at = datetime.now(tz=UTC)
        await record_audit_event(
            session,
            organization_id=current_user.organization_id,
            actor_user_id=current_user.user_id,
            action="api_key.revoke",
            target_type="api_key",
            target_id=str(record.id),
            metadata={"key_prefix": record.key_prefix},
        )
        await session.commit()
    return _to_response(record)


@router.post("/{key_id}/rotate", response_model=APIKeyCreatedResponse)
async def rotate_api_key(
    key_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> APIKeyCreatedResponse:
    repo = TenantRepository(session, current_user.organization_id)
    old = await repo.get_api_key(key_id)
    if old is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="api_key_not_found",
            message="API key not found.",
        )
    try:
        plaintext, prefix, key_hash = generate_api_key(pepper=settings.effective_api_key_pepper())
    except SecurityConfigError as exc:
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="auth_not_configured",
            message=str(exc),
        ) from exc

    now = datetime.now(tz=UTC)
    old.revoked_at = now
    new_record = APIKey(
        organization_id=current_user.organization_id,
        name=old.name,
        key_prefix=prefix,
        key_hash=key_hash,
        scopes=list(old.scopes or ["inference"]),
        rate_limit_rpm=old.rate_limit_rpm,
        created_by_user_id=current_user.user_id,
        expires_at=old.expires_at,
    )
    session.add(new_record)
    await session.flush()

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="api_key.rotate",
        target_type="api_key",
        target_id=str(new_record.id),
        metadata={"replaced_key_id": str(old.id), "new_key_prefix": prefix},
    )
    await session.commit()
    base = _to_response(new_record)
    return APIKeyCreatedResponse(**base.model_dump(), key=plaintext)
