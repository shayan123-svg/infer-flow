"""Tenant and endpoint scoped Idempotency-Key management."""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import InferFlowError
from app.database.models import IdempotencyRecord


def compute_request_hash(payload: dict[str, Any]) -> str:
    """Compute a deterministic SHA-256 fingerprint for idempotency conflict detection."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class IdempotencyReplay:
    status_code: int
    response_body: dict[str, Any]
    response_headers: dict[str, str]


async def begin_idempotency(
    session: AsyncSession,
    *,
    organization_id: uuid.UUID,
    endpoint: str,
    idempotency_key: str,
    request_hash: str,
    ttl_seconds: int = 86_400,
) -> tuple[IdempotencyRecord | None, IdempotencyReplay | None]:
    """Claim an idempotency key or return a replay payload; raises 409 on conflict/in-flight."""
    now = datetime.now(tz=UTC)
    existing = (
        await session.execute(
            select(IdempotencyRecord).where(
                IdempotencyRecord.organization_id == organization_id,
                IdempotencyRecord.endpoint == endpoint,
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        )
    ).scalar_one_or_none()

    if existing is not None:
        expires_at = existing.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            existing.request_hash = request_hash
            existing.status = "in_progress"
            existing.status_code = None
            existing.response_body = None
            existing.response_headers = None
            existing.expires_at = now + timedelta(seconds=ttl_seconds)
            await session.flush()
            return existing, None
        if existing.request_hash != request_hash:
            raise InferFlowError(
                status_code=status.HTTP_409_CONFLICT,
                code="idempotency_conflict",
                message="Idempotency-Key was already used with a different request payload.",
            )
        if existing.status == "completed" and existing.response_body is not None:
            return None, IdempotencyReplay(
                status_code=existing.status_code or 200,
                response_body=dict(existing.response_body),
                response_headers=dict(existing.response_headers or {}),
            )
        if existing.status == "in_progress":
            raise InferFlowError(
                status_code=status.HTTP_409_CONFLICT,
                code="idempotency_in_progress",
                message="A request with this Idempotency-Key is currently in progress.",
                retryable=True,
            )
        # Previous attempt failed: allow retry with the same payload.
        existing.status = "in_progress"
        existing.expires_at = now + timedelta(seconds=ttl_seconds)
        await session.flush()
        return existing, None

    record = IdempotencyRecord(
        organization_id=organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_hash=request_hash,
        status="in_progress",
        expires_at=now + timedelta(seconds=ttl_seconds),
    )
    session.add(record)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise InferFlowError(
            status_code=status.HTTP_409_CONFLICT,
            code="idempotency_in_progress",
            message="A request with this Idempotency-Key is already being processed.",
            retryable=True,
        ) from exc
    return record, None


async def complete_idempotency(
    session: AsyncSession,
    record: IdempotencyRecord,
    *,
    status_code: int,
    response_body: dict[str, Any],
    response_headers: dict[str, str],
) -> None:
    record.status = "completed"
    record.status_code = status_code
    record.response_body = response_body
    record.response_headers = response_headers
    await session.flush()


async def fail_idempotency(session: AsyncSession, record: IdempotencyRecord) -> None:
    record.status = "failed"
    await session.flush()
