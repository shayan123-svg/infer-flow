"""OpenAI-compatible inference data-plane router (/v1/chat/completions)."""

from __future__ import annotations

from typing import Any, cast

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthenticatedAPIKey,
    enforce_rate_limit,
    get_app_settings,
    get_metrics_registry,
    get_redis_client,
    require_inference_api_key,
)
from app.core.config import Settings
from app.core.errors import resolve_request_id
from app.core.metrics import MetricsRegistry
from app.database.session import get_db_session
from app.services.gateway.schemas import ChatCompletionRequest, ChatCompletionResponse
from app.services.gateway.service import execute_chat_completion, prepare_streaming_completion
from app.services.providers.health import ModelHealthTracker

router = APIRouter(prefix="/v1", tags=["inference"])


@router.post(
    "/chat/completions",
    response_model=ChatCompletionResponse,
)
async def chat_completions(
    payload: ChatCompletionRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    api_key: AuthenticatedAPIKey = Depends(require_inference_api_key()),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
    redis_client: Redis | None = Depends(get_redis_client),
    metrics: MetricsRegistry | None = Depends(get_metrics_registry),
) -> Response:
    """Execute a routed OpenAI-compatible chat completion (JSON or SSE streaming)."""
    request_id = resolve_request_id(request)
    await enforce_rate_limit(
        redis_client=redis_client,
        settings=settings,
        bucket_key=f"org:{api_key.organization_id}:key:{api_key.api_key_id}",
        limit=api_key.rate_limit_rpm,
    )
    health_tracker = cast(ModelHealthTracker, request.app.state.health_tracker)
    adapter_override = getattr(request.app.state, "adapter_factory_override", None)
    tracer = getattr(request.app.state, "tracer", None)

    if payload.stream:
        session_factory = request.app.state.db_session_factory
        stream_iter, headers = await prepare_streaming_completion(
            request_payload=payload,
            api_key=api_key,
            request_id=request_id,
            session_factory=session_factory,
            settings=settings,
            health_tracker=health_tracker,
            metrics=metrics,
            adapter_factory_override=adapter_override,
        )
        return StreamingResponse(
            stream_iter,
            media_type="text/event-stream",
            headers=headers,
        )

    cleaned_idem = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    result, headers = await execute_chat_completion(
        request_payload=payload,
        api_key=api_key,
        request_id=request_id,
        idempotency_key=cleaned_idem,
        session=session,
        settings=settings,
        redis_client=redis_client,
        health_tracker=health_tracker,
        metrics=metrics,
        tracer=cast(Any, tracer),
        adapter_factory_override=adapter_override,
    )
    return JSONResponse(
        status_code=200,
        content=result.model_dump(mode="json"),
        headers=headers,
    )
