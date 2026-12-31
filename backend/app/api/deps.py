"""FastAPI authentication, RBAC, tenant scoping, and infrastructure dependencies."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

from fastapi import Depends, Header, Request, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.metrics import MetricsRegistry
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import (
    SecurityConfigError,
    TokenError,
    decode_access_token,
    extract_api_key_prefix,
    verify_api_key,
)
from app.database.models import APIKey, Membership, Organization, User
from app.database.session import get_db_session

ROLE_HIERARCHY: dict[str, int] = {
    "viewer": 1,
    "developer": 2,
    "admin": 3,
    "owner": 4,
}


@dataclass(frozen=True)
class AuthenticatedUser:
    """Dashboard/control-plane user authenticated via JWT session."""

    user_id: uuid.UUID
    email: str
    organization_id: uuid.UUID
    role: str


@dataclass(frozen=True)
class AuthenticatedAPIKey:
    """Inference or scoped automation client authenticated via InferFlow API key."""

    api_key_id: uuid.UUID
    organization_id: uuid.UUID
    scopes: frozenset[str]
    rate_limit_rpm: int | None


@dataclass(frozen=True)
class ControlPlanePrincipal:
    """Unified principal for control-plane endpoints (JWT user or scoped API key)."""

    organization_id: uuid.UUID
    actor_user_id: uuid.UUID | None
    actor_api_key_id: uuid.UUID | None
    role: str | None
    scopes: frozenset[str]


def get_app_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


def get_redis_client(request: Request) -> Redis | None:
    return cast(Redis | None, getattr(request.app.state, "redis_client", None))


def get_metrics_registry(request: Request) -> MetricsRegistry | None:
    return cast(MetricsRegistry | None, getattr(request.app.state, "metrics", None))


def _extract_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="missing_authorization",
            message="Authorization header with Bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    parts = authorization.strip().split(None, 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_authorization",
            message="Authorization header must use Bearer scheme.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return parts[1].strip()


async def get_current_user(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> AuthenticatedUser:
    """Authenticate a dashboard/control-plane user from a signed JWT."""
    token = _extract_bearer_token(authorization)
    if token.startswith("ifk_"):
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_token_type",
            message="A dashboard session token is required for this endpoint.",
        )
    try:
        claims = decode_access_token(
            token,
            secret=settings.effective_jwt_secret(),
            algorithm=settings.jwt_algorithm,
        )
    except (TokenError, SecurityConfigError) as exc:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_session_token",
            message=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = (
        await session.execute(select(User).where(User.id == claims.user_id))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_session_token",
            message="User account is inactive or not found.",
        )

    membership = (
        await session.execute(
            select(Membership).where(
                Membership.user_id == claims.user_id,
                Membership.organization_id == claims.organization_id,
            )
        )
    ).scalar_one_or_none()
    if membership is None:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="organization_access_denied",
            message="User does not belong to the requested organization.",
        )

    return AuthenticatedUser(
        user_id=user.id,
        email=user.email,
        organization_id=membership.organization_id,
        role=membership.role,
    )


def require_role(minimum_role: str) -> Callable[..., Awaitable[AuthenticatedUser]]:
    """Dependency factory enforcing RBAC minimum role on dashboard JWT principals."""
    min_level = ROLE_HIERARCHY[minimum_role]

    async def _check(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if ROLE_HIERARCHY.get(user.role, 0) < min_level:
            raise InferFlowError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="insufficient_role",
                message=f"Role '{minimum_role}' or higher is required.",
            )
        return user

    return _check


async def get_authenticated_api_key(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> AuthenticatedAPIKey:
    """Authenticate an InferFlow API key strictly for inference/scoped automation."""
    token = _extract_bearer_token(authorization)
    if not token.startswith("ifk_"):
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_api_key",
            message="A valid InferFlow API key is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    pepper = settings.effective_api_key_pepper()
    if not pepper:
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="auth_not_configured",
            message="API key verification is not configured.",
        )

    prefix = extract_api_key_prefix(token)
    candidates = (
        (await session.execute(select(APIKey).where(APIKey.key_prefix == prefix))).scalars().all()
    )

    matched: APIKey | None = None
    for candidate in candidates:
        if verify_api_key(token, candidate.key_hash, pepper=pepper):
            matched = candidate
            break

    if matched is None:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_api_key",
            message="Invalid API key.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if matched.revoked_at is not None:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="api_key_revoked",
            message="API key has been revoked.",
        )

    now = datetime.now(tz=UTC)
    if matched.expires_at is not None and matched.expires_at <= now:
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="api_key_expired",
            message="API key has expired.",
        )

    matched.last_used_at = now
    await session.flush()

    return AuthenticatedAPIKey(
        api_key_id=matched.id,
        organization_id=matched.organization_id,
        scopes=frozenset(str(s) for s in (matched.scopes or [])),
        rate_limit_rpm=matched.rate_limit_rpm,
    )


def require_inference_api_key() -> Callable[..., Awaitable[AuthenticatedAPIKey]]:
    """Require an active InferFlow API key carrying the 'inference' scope."""

    async def _check(
        api_key: AuthenticatedAPIKey = Depends(get_authenticated_api_key),
    ) -> AuthenticatedAPIKey:
        if "inference" not in api_key.scopes and "admin" not in api_key.scopes:
            raise InferFlowError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="missing_scope",
                message="API key lacks the 'inference' scope.",
            )
        return api_key

    return _check


async def enforce_rate_limit(
    *,
    redis_client: Redis | None,
    settings: Settings,
    bucket_key: str,
    limit: int | None = None,
) -> None:
    """Apply Redis sliding-window rate limiting and raise 429 on breach."""
    limiter = SlidingWindowRateLimiter(
        redis_client,
        enabled=settings.rate_limit_enabled,
        fail_open=settings.rate_limit_fail_open,
    )
    effective_limit = limit if limit is not None else settings.rate_limit_requests_per_minute
    result = await limiter.check(bucket_key=bucket_key, limit=effective_limit)
    if not result.allowed:
        raise InferFlowError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="rate_limit_exceeded",
            message="Rate limit exceeded. Retry after cooldown.",
            retryable=True,
            headers={"Retry-After": str(result.retry_after_seconds)},
        )


async def get_organization_or_404(
    session: AsyncSession,
    organization_id: uuid.UUID,
) -> Organization:
    org = (
        await session.execute(select(Organization).where(Organization.id == organization_id))
    ).scalar_one_or_none()
    if org is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="organization_not_found",
            message="Organization not found.",
        )
    return org
