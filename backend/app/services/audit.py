"""Security and administrative audit event recording service."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact_value
from app.core.request_context import get_request_id
from app.database.models import AuditLog


async def record_audit_event(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    action: str,
    target_type: str,
    outcome: str = "success",
    target_id: str | None = None,
    actor_user_id: uuid.UUID | None = None,
    actor_api_key_id: uuid.UUID | None = None,
    request_id: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Persist an audit event after recursively redacting sensitive metadata."""
    safe_metadata = redact_value(metadata or {})
    if not isinstance(safe_metadata, dict):
        safe_metadata = {}
    event = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        actor_api_key_id=actor_api_key_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        outcome=outcome,
        request_id=request_id or get_request_id(),
        metadata_json=safe_metadata,
    )
    session.add(event)
    await session.flush()
    return event
