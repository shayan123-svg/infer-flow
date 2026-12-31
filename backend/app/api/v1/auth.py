"""Dashboard authentication, organization settings, and RBAC membership endpoints."""

from __future__ import annotations

import re
import secrets
import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    ROLE_HIERARCHY,
    AuthenticatedUser,
    get_app_settings,
    get_current_user,
    get_organization_or_404,
    require_role,
)
from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.security import (
    SecurityConfigError,
    create_access_token,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.database.models import Membership, Organization, RoutingPolicy, User
from app.database.session import get_db_session
from app.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["auth"])

RoleLiteral = Literal["owner", "admin", "developer", "viewer"]
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_email(email: str) -> str:
    cleaned = email.strip().lower()
    if not _EMAIL_RE.fullmatch(cleaned) or len(cleaned) > 320:
        raise ValueError("Invalid email address.")
    return cleaned


def _slugify(name: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not base:
        base = "org"
    return f"{base[:90]}-{secrets.token_hex(4)}"


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(min_length=10, max_length=128)
    organization_name: str = Field(min_length=2, max_length=160)

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    password: str = Field(min_length=1, max_length=128)
    organization_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_at: datetime
    user_id: uuid.UUID
    email: str
    organization_id: uuid.UUID
    role: str


class MembershipSummary(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    role: str


class MeResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    active_organization_id: uuid.UUID
    active_role: str
    memberships: list[MembershipSummary]


class OrganizationResponse(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    monthly_token_quota: int | None
    monthly_cost_quota_usd: Decimal | None
    exact_cache_enabled: bool
    semantic_cache_enabled: bool


class OrganizationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=2, max_length=200)
    monthly_token_quota: int | None = Field(default=None, ge=0)
    monthly_cost_quota_usd: Decimal | None = Field(default=None, ge=Decimal("0"))
    exact_cache_enabled: bool | None = None
    semantic_cache_enabled: bool | None = None


class MembershipCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str
    role: RoleLiteral = "viewer"

    @field_validator("email")
    @classmethod
    def _validate_email(cls, value: str) -> str:
        return _normalize_email(value)


class MembershipResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    role: str


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    """Create a user, an initial organization, owner membership, and default balanced policy."""
    if not settings.allow_public_registration:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="registration_disabled",
            message="Public registration is disabled.",
        )

    existing = (
        await session.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if existing is not None:
        raise InferFlowError(
            status_code=status.HTTP_409_CONFLICT,
            code="email_already_registered",
            message="An account with this email already exists.",
        )

    user = User(email=payload.email, password_hash=hash_password(payload.password))
    org = Organization(
        name=payload.organization_name.strip(), slug=_slugify(payload.organization_name)
    )
    session.add_all([user, org])
    await session.flush()

    membership = Membership(organization_id=org.id, user_id=user.id, role="owner")
    default_policy = RoutingPolicy(
        organization_id=org.id,
        name="balanced",
        strategy="balanced",
        configuration={},
        version=1,
        is_active=True,
    )
    session.add_all([membership, default_policy])
    await session.flush()

    await record_audit_event(
        session,
        organization_id=org.id,
        actor_user_id=user.id,
        action="auth.register",
        target_type="user",
        target_id=str(user.id),
    )
    try:
        token, expires_at = create_access_token(
            user_id=user.id,
            organization_id=org.id,
            role="owner",
            secret=settings.effective_jwt_secret(),
            expires_minutes=settings.jwt_expire_minutes,
            algorithm=settings.jwt_algorithm,
        )
    except SecurityConfigError as exc:
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="auth_not_configured",
            message=str(exc),
        ) from exc

    await session.commit()
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user_id=user.id,
        email=user.email,
        organization_id=org.id,
        role="owner",
    )


@router.post("/login", response_model=AuthTokenResponse)
async def login(
    payload: LoginRequest,
    settings: Settings = Depends(get_app_settings),
    session: AsyncSession = Depends(get_db_session),
) -> AuthTokenResponse:
    """Authenticate with email and password and issue a short-lived session JWT."""
    user = (
        await session.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if (
        user is None
        or not user.is_active
        or not user.password_hash
        or not verify_password(payload.password, user.password_hash)
    ):
        raise InferFlowError(
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_credentials",
            message="Invalid email or password.",
        )

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)

    stmt = select(Membership).where(Membership.user_id == user.id)
    if payload.organization_id is not None:
        stmt = stmt.where(Membership.organization_id == payload.organization_id)
    membership = (
        await session.execute(stmt.order_by(Membership.created_at.asc()).limit(1))
    ).scalar_one_or_none()
    if membership is None:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="organization_access_denied",
            message="User is not a member of the requested organization.",
        )

    await record_audit_event(
        session,
        organization_id=membership.organization_id,
        actor_user_id=user.id,
        action="auth.login",
        target_type="user",
        target_id=str(user.id),
    )
    try:
        token, expires_at = create_access_token(
            user_id=user.id,
            organization_id=membership.organization_id,
            role=membership.role,
            secret=settings.effective_jwt_secret(),
            expires_minutes=settings.jwt_expire_minutes,
            algorithm=settings.jwt_algorithm,
        )
    except SecurityConfigError as exc:
        raise InferFlowError(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            code="auth_not_configured",
            message=str(exc),
        ) from exc

    await session.commit()
    return AuthTokenResponse(
        access_token=token,
        expires_at=expires_at,
        user_id=user.id,
        email=user.email,
        organization_id=membership.organization_id,
        role=membership.role,
    )


@router.get("/me", response_model=MeResponse)
async def me(
    current_user: AuthenticatedUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session),
) -> MeResponse:
    """Return current authenticated user profile and tenant memberships."""
    rows = (
        await session.execute(
            select(Membership, Organization)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(Membership.user_id == current_user.user_id)
            .order_by(Organization.name.asc())
        )
    ).all()
    memberships = [
        MembershipSummary(
            organization_id=org.id,
            organization_name=org.name,
            role=membership.role,
        )
        for membership, org in rows
    ]
    return MeResponse(
        user_id=current_user.user_id,
        email=current_user.email,
        active_organization_id=current_user.organization_id,
        active_role=current_user.role,
        memberships=memberships,
    )


@router.get("/organization", response_model=OrganizationResponse)
async def get_current_organization(
    current_user: AuthenticatedUser = Depends(require_role("viewer")),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    """Return active organization configuration and cache/quota settings."""
    org = await get_organization_or_404(session, current_user.organization_id)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        monthly_token_quota=org.monthly_token_quota,
        monthly_cost_quota_usd=org.monthly_cost_quota_usd,
        exact_cache_enabled=org.exact_cache_enabled,
        semantic_cache_enabled=org.semantic_cache_enabled,
    )


@router.patch("/organization", response_model=OrganizationResponse)
async def update_current_organization(
    payload: OrganizationUpdateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> OrganizationResponse:
    """Update organization quotas and opt-in cache toggles (admin/owner only)."""
    org = await get_organization_or_404(session, current_user.organization_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(org, field, value.strip() if isinstance(value, str) else value)

    await record_audit_event(
        session,
        organization_id=org.id,
        actor_user_id=current_user.user_id,
        action="organization.update",
        target_type="organization",
        target_id=str(org.id),
        metadata={"updated_fields": sorted(updates.keys())},
    )
    await session.commit()
    await session.refresh(org)
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        monthly_token_quota=org.monthly_token_quota,
        monthly_cost_quota_usd=org.monthly_cost_quota_usd,
        exact_cache_enabled=org.exact_cache_enabled,
        semantic_cache_enabled=org.semantic_cache_enabled,
    )


@router.get("/organizations/{org_id}/memberships", response_model=list[MembershipResponse])
async def list_memberships(
    org_id: uuid.UUID,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> list[MembershipResponse]:
    """List tenant memberships (strictly scoped to the caller's active organization)."""
    if org_id != current_user.organization_id:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="cross_tenant_denied",
            message="Access to another organization is forbidden.",
        )
    rows = (
        await session.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.organization_id == org_id)
            .order_by(Membership.created_at.asc())
        )
    ).all()
    return [
        MembershipResponse(
            id=m.id,
            organization_id=m.organization_id,
            user_id=m.user_id,
            email=u.email,
            role=m.role,
        )
        for m, u in rows
    ]


@router.post(
    "/organizations/{org_id}/memberships",
    response_model=MembershipResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upsert_membership(
    org_id: uuid.UUID,
    payload: MembershipCreateRequest,
    current_user: AuthenticatedUser = Depends(require_role("admin")),
    session: AsyncSession = Depends(get_db_session),
) -> MembershipResponse:
    """Assign or update a user's RBAC role within the caller's organization."""
    if org_id != current_user.organization_id:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="cross_tenant_denied",
            message="Access to another organization is forbidden.",
        )
    if ROLE_HIERARCHY[payload.role] > ROLE_HIERARCHY[current_user.role]:
        raise InferFlowError(
            status_code=status.HTTP_403_FORBIDDEN,
            code="role_escalation_denied",
            message="Cannot grant a role higher than your own.",
        )

    user = (
        await session.execute(select(User).where(User.email == payload.email))
    ).scalar_one_or_none()
    if user is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="user_not_found",
            message="No account found for the given email.",
        )

    existing = (
        await session.execute(
            select(Membership).where(
                Membership.organization_id == org_id,
                Membership.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        if ROLE_HIERARCHY[existing.role] > ROLE_HIERARCHY[current_user.role]:
            raise InferFlowError(
                status_code=status.HTTP_403_FORBIDDEN,
                code="role_escalation_denied",
                message="Cannot modify a membership higher than your own role.",
            )
        existing.role = payload.role
        membership = existing
    else:
        membership = Membership(organization_id=org_id, user_id=user.id, role=payload.role)
        session.add(membership)
        await session.flush()

    await record_audit_event(
        session,
        organization_id=org_id,
        actor_user_id=current_user.user_id,
        action="membership.upsert",
        target_type="membership",
        target_id=str(membership.id),
        metadata={"target_user_id": str(user.id), "role": payload.role},
    )
    await session.commit()
    return MembershipResponse(
        id=membership.id,
        organization_id=membership.organization_id,
        user_id=membership.user_id,
        email=user.email,
        role=membership.role,
    )
