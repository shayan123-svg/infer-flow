"""FastAPI application factory and lifespan management."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.gateway import router as gateway_router
from app.api.health import router as health_router
from app.api.metrics import router as metrics_router
from app.api.v1 import v1_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.metrics import MetricsRegistry, create_metrics_registry
from app.core.observability import configure_tracer
from app.core.redis import create_redis_client
from app.database.session import create_db_engine, create_session_factory
from app.middleware.body_limit import BodySizeLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.trusted_host import NormalizedTrustedHostMiddleware
from app.services.providers.health import ModelHealthTracker


class _PrometheusHTTPMiddleware:
    """Records low-cardinality HTTP request count and duration metrics."""

    def __init__(self, app: ASGIApp, *, registry: MetricsRegistry) -> None:
        self.app = app
        self.registry = registry

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        method = str(scope.get("method") or "UNKNOWN")
        status_code = 500
        start = time.perf_counter()

        async def _send_wrapper(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message.get("status") or 500)
            await send(message)

        try:
            await self.app(scope, receive, _send_wrapper)
        finally:
            route_obj = scope.get("route")
            route_path = getattr(route_obj, "path", None)
            label_route = str(route_path) if route_path else "unmatched"
            elapsed = time.perf_counter() - start
            self.registry.http_requests_total.labels(
                method=method,
                route=label_route,
                status_code=str(status_code),
            ).inc()
            self.registry.http_request_duration_seconds.labels(
                method=method,
                route=label_route,
            ).observe(elapsed)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the InferFlow FastAPI application."""
    app_settings = settings or get_settings()
    configure_logging(
        log_level=app_settings.log_level,
        environment=app_settings.app_env,
    )
    metrics_registry = create_metrics_registry()
    tracer = configure_tracer(
        service_name=app_settings.otel_service_name,
        enabled=app_settings.otel_enabled,
    )
    health_tracker = ModelHealthTracker(
        failure_threshold=app_settings.provider_cooldown_failure_threshold,
        cooldown_seconds=app_settings.provider_cooldown_seconds,
    )

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(
            app_settings.database_url.get_secret_value(),
            pool_size=app_settings.database_pool_size,
            max_overflow=app_settings.database_max_overflow,
            ssl_mode=app_settings.database_ssl_mode,
            statement_cache_size=app_settings.database_statement_cache_size,
        )
        session_factory = create_session_factory(engine)
        redis_client = create_redis_client(
            app_settings.redis_url.get_secret_value(),
            timeout_seconds=app_settings.health_check_timeout_seconds,
        )

        app_instance.state.db_engine = engine
        app_instance.state.db_session_factory = session_factory
        app_instance.state.redis_client = redis_client

        try:
            yield
        finally:
            await redis_client.aclose()
            await engine.dispose()

    application = FastAPI(
        title="InferFlow API",
        version="0.2.0",
        lifespan=lifespan,
    )
    application.state.settings = app_settings
    application.state.metrics = metrics_registry
    application.state.tracer = tracer
    application.state.health_tracker = health_tracker

    register_exception_handlers(application)

    # Starlette executes add_middleware in LIFO order:
    # RequestID -> TrustedHost -> CORS -> Prometheus -> BodySizeLimit -> route handler.
    application.add_middleware(
        BodySizeLimitMiddleware,
        max_bytes=app_settings.max_request_body_bytes,
    )
    if app_settings.prometheus_enabled:
        application.add_middleware(_PrometheusHTTPMiddleware, registry=metrics_registry)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.frontend_origin,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
        expose_headers=[
            "X-Request-ID",
            "X-InferFlow-Model-ID",
            "X-InferFlow-Cache-Status",
            "X-InferFlow-Policy-Version",
            "X-InferFlow-Attempt-Count",
            "X-InferFlow-Usage-Source",
            "X-Idempotent-Replay",
        ],
    )
    application.add_middleware(
        NormalizedTrustedHostMiddleware,
        allowed_hosts=app_settings.effective_allowed_hosts(),
    )
    application.add_middleware(RequestIDMiddleware)

    application.include_router(health_router)
    application.include_router(metrics_router)
    application.include_router(gateway_router)
    application.include_router(v1_router)
    return application


app = create_app()
