"""Async SQLAlchemy engine and session factory helpers."""

from __future__ import annotations

import ssl
from collections.abc import AsyncIterator
from typing import Any, cast

from fastapi import Request
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def normalize_async_database_url(database_url: str) -> str:
    """Ensure a PostgreSQL URL uses the asyncpg driver while preserving options."""
    url = make_url(database_url)
    if url.drivername in {"postgresql", "postgres"}:
        url = url.set(drivername="postgresql+asyncpg")
    return url.render_as_string(hide_password=False)


def _build_ssl_connect_arg(ssl_mode: str) -> bool | ssl.SSLContext:
    normalized = ssl_mode.strip().lower()
    if normalized == "disable":
        return False
    if normalized in {"require", "allow", "prefer"}:
        context = ssl.create_default_context()
        if normalized == "require":
            context.check_hostname = False
            context.verify_mode = ssl.CERT_NONE
        return context
    if normalized == "verify-ca":
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_REQUIRED
        return context
    if normalized == "verify-full":
        return ssl.create_default_context()
    raise ValueError(f"Unsupported DATABASE_SSL_MODE: {ssl_mode}")


def create_db_engine(
    database_url: str,
    *,
    pool_size: int = 5,
    max_overflow: int = 10,
    ssl_mode: str | None = None,
    statement_cache_size: int | None = None,
) -> AsyncEngine:
    """Create a configured SQLAlchemy 2 async engine (local Postgres or Supabase-compatible)."""
    normalized_url = normalize_async_database_url(database_url)
    connect_args: dict[str, Any] = {}
    if ssl_mode is not None:
        connect_args["ssl"] = _build_ssl_connect_arg(ssl_mode)
    if statement_cache_size is not None:
        connect_args["statement_cache_size"] = statement_cache_size
    kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "pool_size": pool_size,
        "max_overflow": max_overflow,
    }
    if connect_args:
        kwargs["connect_args"] = connect_args
    return create_async_engine(normalized_url, **kwargs)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create an async session factory bound to the given engine."""
    return async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield an async database session from application state."""
    session_factory = cast(
        async_sessionmaker[AsyncSession],
        request.app.state.db_session_factory,
    )
    async with session_factory() as session:
        yield session
