"""Liveness and readiness health check endpoints."""

from __future__ import annotations

import asyncio
import logging
from typing import Literal, cast

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.config import Settings
from app.core.errors import resolve_request_id

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])

DependencyState = Literal["ok", "unavailable"]


class LivenessResponse(BaseModel):
    """Process liveness response schema."""

    status: Literal["ok"]
    request_id: str


class ReadinessChecks(BaseModel):
    """Per-dependency readiness status."""

    database: DependencyState
    redis: DependencyState


class ReadinessResponse(BaseModel):
    """Service readiness response schema."""

    status: Literal["ok", "unavailable"]
    request_id: str
    checks: ReadinessChecks


async def _check_postgres(engine: AsyncEngine | None, timeout_seconds: float) -> bool:
    if engine is None:
        return False
    try:

        async def _ping() -> None:
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))

        await asyncio.wait_for(_ping(), timeout=timeout_seconds)
        return True
    except Exception as exc:
        logger.warning(
            "Database readiness check failed",
            extra={"dependency": "database", "error_type": type(exc).__name__},
        )
        return False


async def _check_redis(redis_client: Redis | None, timeout_seconds: float) -> bool:
    if redis_client is None:
        return False
    try:
        result = await asyncio.wait_for(redis_client.ping(), timeout=timeout_seconds)
        return bool(result)
    except Exception as exc:
        logger.warning(
            "Redis readiness check failed",
            extra={"dependency": "redis", "error_type": type(exc).__name__},
        )
        return False


@router.get("/health/live", response_model=LivenessResponse)
async def health_live(request: Request) -> LivenessResponse:
    """Return process liveness without external dependency checks."""
    return LivenessResponse(
        status="ok",
        request_id=resolve_request_id(request),
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def health_ready(request: Request) -> JSONResponse:
    """Check PostgreSQL and Redis connectivity with bounded timeouts."""
    request_id = resolve_request_id(request)
    settings = cast(Settings, request.app.state.settings)
    db_engine = cast(AsyncEngine | None, getattr(request.app.state, "db_engine", None))
    redis_client = cast(Redis | None, getattr(request.app.state, "redis_client", None))

    db_ok, redis_ok = await asyncio.gather(
        _check_postgres(db_engine, settings.health_check_timeout_seconds),
        _check_redis(redis_client, settings.health_check_timeout_seconds),
    )

    all_ok = db_ok and redis_ok
    payload = ReadinessResponse(
        status="ok" if all_ok else "unavailable",
        request_id=request_id,
        checks=ReadinessChecks(
            database="ok" if db_ok else "unavailable",
            redis="ok" if redis_ok else "unavailable",
        ),
    )
    http_status = status.HTTP_200_OK if all_ok else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=http_status, content=payload.model_dump())
