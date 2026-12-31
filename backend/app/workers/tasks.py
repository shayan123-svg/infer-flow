"""Background worker job handlers (benchmarks and retention cleanup)."""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    AuditLog,
    CacheMetadata,
    IdempotencyRecord,
    InferenceRequest,
    SemanticCacheEntry,
)
from app.services.benchmarks.runner import execute_benchmark_run

logger = logging.getLogger(__name__)


async def run_retention_cleanup(
    session: AsyncSession,
    *,
    request_retention_days: int = 30,
    audit_retention_days: int = 365,
) -> dict[str, int]:
    """Purge expired cache, idempotency, request metadata, and aged audit records."""
    now = datetime.now(tz=UTC)
    req_cutoff = now - timedelta(days=request_retention_days)
    audit_cutoff = now - timedelta(days=audit_retention_days)

    res_idem = await session.execute(
        delete(IdempotencyRecord).where(IdempotencyRecord.expires_at <= now)
    )
    res_cache_meta = await session.execute(
        delete(CacheMetadata).where(CacheMetadata.expires_at <= now)
    )
    res_sem = await session.execute(
        delete(SemanticCacheEntry).where(SemanticCacheEntry.expires_at <= now)
    )
    res_req = await session.execute(
        delete(InferenceRequest).where(InferenceRequest.created_at <= req_cutoff)
    )
    res_audit = await session.execute(delete(AuditLog).where(AuditLog.created_at <= audit_cutoff))
    await session.commit()

    return {
        "idempotency_deleted": int(getattr(res_idem, "rowcount", 0) or 0),
        "cache_metadata_deleted": int(getattr(res_cache_meta, "rowcount", 0) or 0),
        "semantic_cache_deleted": int(getattr(res_sem, "rowcount", 0) or 0),
        "inference_requests_deleted": int(getattr(res_req, "rowcount", 0) or 0),
        "audit_logs_deleted": int(getattr(res_audit, "rowcount", 0) or 0),
    }


async def process_job(
    session: AsyncSession,
    job: dict[str, Any],
    *,
    request_retention_days: int = 30,
    audit_retention_days: int = 365,
) -> dict[str, Any]:
    """Dispatch a single decoded worker job payload."""
    job_type = str(job.get("job_type") or "")
    if job_type == "benchmark_run":
        run_id = uuid.UUID(str(job["run_id"]))
        org_id = uuid.UUID(str(job["organization_id"]))
        run = await execute_benchmark_run(session, run_id=run_id, organization_id=org_id)
        return {"job_type": job_type, "run_id": str(run.id), "status": run.status}
    if job_type == "retention_cleanup":
        counts = await run_retention_cleanup(
            session,
            request_retention_days=request_retention_days,
            audit_retention_days=audit_retention_days,
        )
        return {"job_type": job_type, "status": "completed", **counts}
    raise ValueError(f"Unknown worker job_type: {job_type}")
