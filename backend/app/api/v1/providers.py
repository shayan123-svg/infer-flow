"""Provider registry endpoints with AES-256-GCM encryption and SSRF validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_app_settings, require_role
from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.security import (
    CredentialEncryptor,
    SecurityConfigError,
    UnsafeURLError,
    validate_outbound_url,
)
from app.database.models import Provider
from app.database.repositories import TenantRepository
from app.database.session import get_db_session
from app.services.audit import record_audit_event

router = APIRouter(prefix="/providers", tags=["providers"])

ProviderType = Literal["openai_compatible", "openrouter", "gemini", "ollama", "mock"]


def _validate_provider_url(
    provider_type: str, base_url: str | None, settings: Settings
) -> str | None:
    if base_url is None:
        return None
    allow_loopback = provider_type == "ollama" and settings.allow_local_ollama
    try:
        return validate_outbound_url(
            base_url,
            allow_private=settings.allow_private_provider_urls,
            allow_loopback=allow_loopback,
        )
    except UnsafeURLError as exc:
        raise InferFlowError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="unsafe_provider_url",
            message=str(exc),
        ) from exc


class ProviderCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider_type: ProviderType
    display_name: str = Field(min_length=1, max_length=160)
    base_url: str | None = Field(default=None, max_length=512)
    credentials: dict[str, Any] | None = None
    extra_config: dict[str, Any] = Field(default_factory=dict)
    region: str | None = Field(default=None, max_length=64)
    enabled: bool = True


class ProviderUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=160)
    base_url: str | None = Field(default=None, max_length=512)
    credentials: dict[str, Any] | None = None
    extra_config: dict[str, Any] | None = None
    region: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None


class ProviderResponse(BaseModel):
    """Safe provider representation; never exposes plaintext or ciphertext credentials."""

    id: uuid.UUID
    organization_id: uuid.UUID
    provider_type: str
    display_name: str
    base_url: str | None
    has_credentials: bool
    credential_key_version: str
    extra_config: dict[str, Any]
    region: str | None
    enabled: bool
    created_at: datetime
    updated_at: datetime


def _to_response(record: Provider) -> ProviderResponse:
    return ProviderResponse(
        id=record.id,
        organization_id=record.organization_id,
        provider_type=record.provider_type,
        display_name=record.display_name,
        base_url=record.base_url,
        has_credentials=bool(record.encrypted_credentials),
        credential_key_version=record.credential_key_version,
        extra_config=dict(record.extra_config or {}),
        region=record.region,
        enabled=record.enabled,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


@router.get("", response_model=list[ProviderResponse])
async def list_providers(
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProviderResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    return [_to_response(p) for p in await repo.list_providers()]


@router.get("/{provider_id}", response_model=ProviderResponse)
async def get_provider(
    provider_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> ProviderResponse:
    repo = TenantRepository(session, current_user.organization_id)
    provider = await repo.get_provider(provider_id)
    if provider is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="provider_not_found",
            message="Provider not found.",
        )
    return _to_response(provider)


@router.post("", response_model=ProviderResponse, status_code=status.HTTP_201_CREATED)
async def create_provider(
    payload: ProviderCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> ProviderResponse:
    if payload.provider_type == "mock" and not settings.enable_mock_provider:
        raise InferFlowError(
            status_code=status.HTTP_400_BAD_REQUEST,
            code="mock_provider_disabled",
            message="Mock provider is disabled in this environment.",
        )
    validated_url = _validate_provider_url(payload.provider_type, payload.base_url, settings)
    provider_id = uuid.uuid4()
    encrypted_creds: str | None = None
    key_version = settings.provider_encryption_key_version

    if payload.credentials:
        try:
            encryptor = CredentialEncryptor.from_settings(settings)
            encrypted_creds, key_version = encryptor.encrypt_credentials(
                payload.credentials,
                organization_id=current_user.organization_id,
                provider_id=provider_id,
            )
        except SecurityConfigError as exc:
            raise InferFlowError(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                code="encryption_not_configured",
                message=str(exc),
            ) from exc

    record = Provider(
        id=provider_id,
        organization_id=current_user.organization_id,
        provider_type=payload.provider_type,
        display_name=payload.display_name.strip(),
        base_url=validated_url,
        encrypted_credentials=encrypted_creds,
        credential_key_version=key_version,
        extra_config=payload.extra_config,
        region=payload.region,
        enabled=payload.enabled,
    )
    session.add(record)
    await session.flush()

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="provider.create",
        target_type="provider",
        target_id=str(record.id),
        metadata={
            "provider_type": record.provider_type,
            "has_credentials": bool(encrypted_creds),
            "credential_key_version": key_version,
        },
    )
    await session.commit()
    await session.refresh(record)
    return _to_response(record)


@router.patch("/{provider_id}", response_model=ProviderResponse)
async def update_provider(
    provider_id: uuid.UUID,
    payload: ProviderUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> ProviderResponse:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_provider(provider_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="provider_not_found",
            message="Provider not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "base_url" in updates:
        record.base_url = _validate_provider_url(
            record.provider_type, updates["base_url"], settings
        )
    if "display_name" in updates and updates["display_name"] is not None:
        record.display_name = str(updates["display_name"]).strip()
    if "extra_config" in updates and updates["extra_config"] is not None:
        record.extra_config = updates["extra_config"]
    if "region" in updates:
        record.region = updates["region"]
    if "enabled" in updates and updates["enabled"] is not None:
        record.enabled = bool(updates["enabled"])
    if "credentials" in updates:
        if updates["credentials"] is None:
            record.encrypted_credentials = None
        else:
            try:
                encryptor = CredentialEncryptor.from_settings(settings)
                ciphertext, key_version = encryptor.encrypt_credentials(
                    updates["credentials"],
                    organization_id=current_user.organization_id,
                    provider_id=record.id,
                )
            except SecurityConfigError as exc:
                raise InferFlowError(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    code="encryption_not_configured",
                    message=str(exc),
                ) from exc
            record.encrypted_credentials = ciphertext
            record.credential_key_version = key_version

    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="provider.update",
        target_type="provider",
        target_id=str(record.id),
        metadata={"updated_fields": sorted(updates.keys())},
    )
    await session.commit()
    await session.refresh(record)
    return _to_response(record)


@router.delete("/{provider_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_provider(
    provider_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> Response:
    repo = TenantRepository(session, current_user.organization_id)
    record = await repo.get_provider(provider_id)
    if record is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="provider_not_found",
            message="Provider not found.",
        )
    await session.delete(record)
    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="provider.delete",
        target_type="provider",
        target_id=str(provider_id),
        metadata={"provider_type": record.provider_type},
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
