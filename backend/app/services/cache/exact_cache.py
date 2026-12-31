"""Tenant-safe Redis exact response cache with bounded payload size and namespace invalidation."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import CacheMetadata
from app.services.cache.canonicalizer import build_redis_cache_key

logger = logging.getLogger(__name__)


class ExactCacheService:
    """Manages tenant-isolated exact cache entries in Redis with namespace versioning."""

    def __init__(
        self,
        redis_client: Redis | None,
        *,
        ttl_seconds: int = 300,
        max_payload_bytes: int = 262_144,
    ) -> None:
        self.redis = redis_client
        self.ttl_seconds = ttl_seconds
        self.max_payload_bytes = max_payload_bytes

    def _namespace_key(self, organization_id: uuid.UUID) -> str:
        return f"cache:ns:{organization_id}"

    async def get_namespace_version(self, organization_id: uuid.UUID) -> str:
        if self.redis is None:
            return "v1"
        try:
            value = await self.redis.get(self._namespace_key(organization_id))
            return str(value) if value else "v1"
        except Exception as exc:
            logger.warning(
                "Exact cache namespace lookup failed",
                extra={"error_type": type(exc).__name__},
            )
            return "v1"

    async def invalidate_organization(self, organization_id: uuid.UUID) -> str:
        """Rotate an organization's namespace version so prior exact cache keys miss immediately."""
        new_version = f"v-{int(datetime.now(tz=UTC).timestamp() * 1000)}"
        if self.redis is not None:
            try:
                await self.redis.set(self._namespace_key(organization_id), new_version)
            except Exception as exc:
                logger.warning(
                    "Exact cache invalidation failed",
                    extra={"error_type": type(exc).__name__},
                )
        return new_version

    async def get(
        self,
        *,
        organization_id: uuid.UUID,
        fingerprint: str,
        namespace_version: str,
    ) -> dict[str, Any] | None:
        if self.redis is None:
            return None
        key = build_redis_cache_key(
            organization_id=organization_id,
            namespace_version=namespace_version,
            fingerprint=fingerprint,
        )
        try:
            raw = await self.redis.get(key)
            if not raw:
                return None
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except Exception as exc:
            logger.warning(
                "Exact cache get failed",
                extra={"error_type": type(exc).__name__},
            )
            return None

    async def set(
        self,
        *,
        organization_id: uuid.UUID,
        fingerprint: str,
        namespace_version: str,
        payload: dict[str, Any],
        model_id: uuid.UUID | None = None,
        prompt_version: str = "v1",
        session: AsyncSession | None = None,
    ) -> bool:
        if self.redis is None:
            return False
        serialized = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
        if len(serialized.encode("utf-8")) > self.max_payload_bytes:
            return False
        key = build_redis_cache_key(
            organization_id=organization_id,
            namespace_version=namespace_version,
            fingerprint=fingerprint,
        )
        try:
            await self.redis.set(key, serialized, ex=self.ttl_seconds)
        except Exception as exc:
            logger.warning(
                "Exact cache set failed",
                extra={"error_type": type(exc).__name__},
            )
            return False

        if session is not None:
            session.add(
                CacheMetadata(
                    organization_id=organization_id,
                    cache_key_hash=fingerprint,
                    cache_type="exact",
                    model_id=model_id,
                    prompt_version=prompt_version,
                    expires_at=datetime.now(tz=UTC) + timedelta(seconds=self.ttl_seconds),
                )
            )
            await session.flush()
        return True
