"""Opt-in tenant-scoped pgvector semantic cache with strict metadata filtering."""

from __future__ import annotations

import hashlib
import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import SemanticCacheEntry


def compute_local_embedding(text: str, *, dim: int = 64) -> list[float]:
    """Deterministic L2-normalized local character n-gram hash embedding (no cloud calls).

    Replaceable with a configured embedding model while keeping embedding_model versioned.
    """
    cleaned = " ".join(text.lower().split())
    vector = [0.0] * dim
    if not cleaned:
        return vector

    padded = f" {cleaned} "
    grams: list[str] = [padded[i : i + 3] for i in range(max(1, len(padded) - 2))]
    grams.extend(cleaned.split())
    for gram in grams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        idx = val % dim
        sign = 1.0 if ((val >> 1) & 1) == 0 else -1.0
        vector[idx] += sign

    norm = math.sqrt(sum(v * v for v in vector))
    if norm <= 1e-12:
        return vector
    return [round(v / norm, 8) for v in vector]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na <= 1e-12 or nb <= 1e-12:
        return 0.0
    return dot / (na * nb)


@dataclass(frozen=True)
class SemanticCacheHit:
    entry_id: uuid.UUID
    payload: dict[str, Any]
    similarity: float
    model_id: uuid.UUID | None


class SemanticCacheService:
    """Tenant-scoped semantic lookup enforcing model_family/prompt/task/format compatibility."""

    def __init__(
        self,
        *,
        embedding_model: str = "local-ngram-v1",
        embedding_dim: int = 64,
        default_threshold: float = 0.95,
        ttl_seconds: int = 600,
    ) -> None:
        self.embedding_model = embedding_model
        self.embedding_dim = embedding_dim
        self.default_threshold = default_threshold
        self.ttl_seconds = ttl_seconds

    async def lookup(
        self,
        session: AsyncSession,
        *,
        organization_id: uuid.UUID,
        query_text: str,
        model_family: str,
        prompt_version: str,
        task_type: str,
        response_format: str,
        similarity_threshold: float | None = None,
    ) -> SemanticCacheHit | None:
        threshold = (
            similarity_threshold if similarity_threshold is not None else self.default_threshold
        )
        query_vec = compute_local_embedding(query_text, dim=self.embedding_dim)
        now = datetime.now(tz=UTC)

        # pgvector cosine distance = 1 - cosine_similarity; scope strictly to tenant & metadata.
        distance_expr = SemanticCacheEntry.embedding.cosine_distance(query_vec)
        stmt = (
            select(SemanticCacheEntry, (1.0 - distance_expr).label("similarity"))
            .where(
                SemanticCacheEntry.organization_id == organization_id,
                SemanticCacheEntry.model_family == model_family,
                SemanticCacheEntry.prompt_version == prompt_version,
                SemanticCacheEntry.task_type == task_type,
                SemanticCacheEntry.response_format == response_format,
                SemanticCacheEntry.embedding_model == self.embedding_model,
                SemanticCacheEntry.embedding_dim == self.embedding_dim,
                SemanticCacheEntry.expires_at > now,
            )
            .order_by(distance_expr.asc())
            .limit(1)
        )
        row = (await session.execute(stmt)).first()
        if row is None:
            return None
        entry, sim_val = row
        similarity = float(sim_val) if sim_val is not None else 0.0
        if similarity < threshold:
            return None
        return SemanticCacheHit(
            entry_id=entry.id,
            payload=dict(entry.response_payload),
            similarity=round(similarity, 6),
            model_id=entry.model_id,
        )

    async def store(
        self,
        session: AsyncSession,
        *,
        organization_id: uuid.UUID,
        query_text: str,
        model_id: uuid.UUID | None,
        model_family: str,
        prompt_version: str,
        task_type: str,
        response_format: str,
        response_payload: dict[str, Any],
    ) -> SemanticCacheEntry:
        vec = compute_local_embedding(query_text, dim=self.embedding_dim)
        entry = SemanticCacheEntry(
            organization_id=organization_id,
            model_id=model_id,
            model_family=model_family,
            prompt_version=prompt_version,
            task_type=task_type,
            response_format=response_format,
            embedding_model=self.embedding_model,
            embedding_dim=self.embedding_dim,
            embedding=vec,
            response_payload=response_payload,
            expires_at=datetime.now(tz=UTC) + timedelta(seconds=self.ttl_seconds),
        )
        session.add(entry)
        await session.flush()
        return entry
