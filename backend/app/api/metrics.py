"""Prometheus metrics exposition endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.metrics import MetricsRegistry

router = APIRouter(tags=["observability"])


@router.get("/metrics")
async def metrics_endpoint(request: Request) -> Response:
    settings: Settings = request.app.state.settings
    if not settings.prometheus_enabled:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="metrics_disabled",
            message="Prometheus metrics endpoint is disabled.",
        )
    registry: MetricsRegistry = request.app.state.metrics
    data = generate_latest(registry.registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)
