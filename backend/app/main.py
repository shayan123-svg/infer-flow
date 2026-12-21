"""FastAPI application factory and lifespan management."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.redis import create_redis_client
from app.database.session import create_db_engine, create_session_factory
from app.middleware.body_limit import BodySizeLimitMiddleware
from app.middleware.request_id import RequestIDMiddleware
from app.middleware.trusted_host import NormalizedTrustedHostMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the InferFlow FastAPI application."""
    app_settings = settings or get_settings()
    configure_logging(
        log_level=app_settings.log_level,
        environment=app_settings.app_env,
    )

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI) -> AsyncIterator[None]:
        engine = create_db_engine(app_settings.database_url.get_secret_value())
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
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = app_settings

    register_exception_handlers(application)

    # Starlette executes add_middleware in LIFO order:
    # RequestID -> TrustedHost -> CORS -> BodySizeLimit -> route handler.
    application.add_middleware(
        BodySizeLimitMiddleware,
        max_bytes=app_settings.max_request_body_bytes,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.frontend_origin,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
        expose_headers=["X-Request-ID"],
    )
    application.add_middleware(
        NormalizedTrustedHostMiddleware,
        allowed_hosts=app_settings.effective_allowed_hosts(),
    )
    application.add_middleware(RequestIDMiddleware)

    application.include_router(health_router)
    return application


app = create_app()
