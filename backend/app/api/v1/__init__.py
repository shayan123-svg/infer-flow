"""Aggregated /api/v1 control-plane router."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1.analytics import router as analytics_router
from app.api.v1.api_keys import router as api_keys_router
from app.api.v1.audit_logs import router as audit_logs_router
from app.api.v1.auth import router as auth_router
from app.api.v1.benchmarks import router as benchmarks_router
from app.api.v1.cache import router as cache_router
from app.api.v1.models import router as models_router
from app.api.v1.providers import router as providers_router
from app.api.v1.requests import router as requests_router
from app.api.v1.routing_policies import router as routing_policies_router

v1_router = APIRouter(prefix="/api/v1")
v1_router.include_router(auth_router)
v1_router.include_router(api_keys_router)
v1_router.include_router(providers_router)
v1_router.include_router(models_router)
v1_router.include_router(routing_policies_router)
v1_router.include_router(requests_router)
v1_router.include_router(analytics_router)
v1_router.include_router(cache_router)
v1_router.include_router(benchmarks_router)
v1_router.include_router(audit_logs_router)

__all__ = ["v1_router"]
