"""Tenant-scoped audit log listing endpoint (admin/owner only)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, require_role
from app.database.repositories import TenantRepository
from app.database.session import get_db_session

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


class AuditLogResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_api_key_id: uuid.UUID | None
    action: str
    target_type: str
    target_id: str | None
    outcome: str
    request_id: str | None
    metadata_json: dict[str, Any]
    created_at: datetime


@router.get("", response_model=list[AuditLogResponse])
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    action: str | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> list[AuditLogResponse]:
    repo = TenantRepository(session, current_user.organization_id)
    records = await repo.list_audit_logs(limit=limit, offset=offset, action=action)
    return [
        AuditLogResponse(
            id=r.id,
            organization_id=r.organization_id,
            actor_user_id=r.actor_user_id,
            actor_api_key_id=r.actor_api_key_id,
            action=r.action,
            target_type=r.target_type,
            target_id=r.target_id,
            outcome=r.outcome,
            request_id=r.request_id,
            metadata_json=dict(r.metadata_json or {}),
            created_at=r.created_at,
        )
        for r in records
    ]
