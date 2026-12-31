"""Manual tenant cache invalidation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedUser, get_redis_client, require_role
from app.database.models import SemanticCacheEntry
from app.database.session import get_db_session
from app.services.audit import record_audit_event
from app.services.cache.exact_cache import ExactCacheService

router = APIRouter(prefix="/cache", tags=["cache"])


class CacheInvalidateResponse(BaseModel):
    exact_namespace_version: str
    semantic_entries_deleted: int


@router.post("/invalidate", response_model=CacheInvalidateResponse)
async def invalidate_cache(
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    redis_client: Redis | None = Depends(get_redis_client),
    session: AsyncSession = Depends(get_db_session),
) -> CacheInvalidateResponse:
    exact_cache = ExactCacheService(redis_client)
    new_version = await exact_cache.invalidate_organization(current_user.organization_id)
    result = await session.execute(
        delete(SemanticCacheEntry).where(
            SemanticCacheEntry.organization_id == current_user.organization_id
        )
    )
    deleted_count = int(getattr(result, "rowcount", 0) or 0)
    await record_audit_event(
        session,
        organization_id=current_user.organization_id,
        actor_user_id=current_user.user_id,
        action="cache.invalidate",
        target_type="organization_cache",
        target_id=str(current_user.organization_id),
        metadata={
            "new_namespace_version": new_version,
            "semantic_entries_deleted": deleted_count,
        },
    )
    await session.commit()
    return CacheInvalidateResponse(
        exact_namespace_version=new_version,
        semantic_entries_deleted=deleted_count,
    )
