"""Inference gateway lifecycle orchestrator (routing, caching, retries, fallback, persistence)."""

from __future__ import annotations

import asyncio
import json
import logging
import time
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, cast

from fastapi import status
from opentelemetry.trace import Tracer
from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthenticatedAPIKey
from app.core.config import Settings
from app.core.errors import InferFlowError, build_error_payload
from app.core.metrics import MetricsRegistry
from app.core.observability import get_noop_tracer
from app.core.security import CredentialEncryptor, DecryptionError, SecurityConfigError
from app.database.models import (
    InferenceAttempt,
    InferenceRequest,
    ModelRecord,
    Organization,
    Provider,
    RoutingPolicy,
    UsageRecord,
)
from app.database.repositories import TenantRepository
from app.services.agents.routing_advisor import run_routing_advisor
from app.services.cache.canonicalizer import build_exact_cache_fingerprint
from app.services.cache.eligibility import (
    check_exact_cache_eligibility,
    check_semantic_cache_eligibility,
)
from app.services.cache.exact_cache import ExactCacheService
from app.services.cache.semantic_cache import SemanticCacheService
from app.services.gateway.idempotency import (
    begin_idempotency,
    complete_idempotency,
    compute_request_hash,
    fail_idempotency,
)
from app.services.gateway.schemas import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    CompletionChoice,
    CompletionChoiceMessage,
    CompletionUsage,
    InferFlowResponseMeta,
)
from app.services.providers.base import (
    NormalizedChatMessage,
    NormalizedChatRequest,
    NormalizedUsage,
    ProviderAdapter,
    ProviderConnectionConfig,
)
from app.services.providers.errors import ProviderError
from app.services.providers.health import ModelHealthTracker
from app.services.providers.registry import build_provider_adapter
from app.services.providers.retry import run_with_retry_and_timeout
from app.services.routing.engine import route_request
from app.services.routing.types import (
    CandidateModel,
    RoutingPolicyConfig,
    RoutingRequestContext,
    RoutingStrategy,
)
from app.services.usage import (
    build_pricing_snapshot,
    estimate_cost_usd,
    estimate_messages_tokens,
    finalize_usage,
)

logger = logging.getLogger(__name__)


def _to_normalized_messages(request: ChatCompletionRequest) -> list[NormalizedChatMessage]:
    return [
        NormalizedChatMessage(
            role=msg.role,
            content=msg.content,
            name=msg.name,
            tool_call_id=msg.tool_call_id,
            tool_calls=msg.tool_calls,
        )
        for msg in request.messages
    ]


def _normalize_stop(stop: str | list[str] | None) -> list[str] | None:
    if stop is None:
        return None
    if isinstance(stop, str):
        return [stop]
    return list(stop)


def _response_format_key(response_format: dict[str, Any] | None) -> str:
    if not response_format:
        return "text"
    return str(response_format.get("type") or "custom")[:64]


def _extract_query_text(request: ChatCompletionRequest) -> str:
    return "\n".join(f"{m.role}: {m.content}" for m in request.messages)


def _build_response_headers(meta: InferFlowResponseMeta) -> dict[str, str]:
    return {
        "X-Request-ID": meta.request_id,
        "X-InferFlow-Model-ID": meta.selected_model_id,
        "X-InferFlow-Cache-Status": meta.cache_status,
        "X-InferFlow-Policy-Version": str(meta.routing_policy_version),
        "X-InferFlow-Attempt-Count": str(meta.attempt_count),
        "X-InferFlow-Usage-Source": meta.usage_source,
    }


def _decrypt_provider_credentials(
    provider: Provider,
    *,
    settings: Settings,
) -> dict[str, Any]:
    if not provider.encrypted_credentials:
        return {}
    try:
        encryptor = CredentialEncryptor.from_settings(settings)
        return encryptor.decrypt_credentials(
            provider.encrypted_credentials,
            key_version=provider.credential_key_version,
            organization_id=provider.organization_id,
            provider_id=provider.id,
        )
    except (SecurityConfigError, DecryptionError) as exc:
        raise InferFlowError(
            status_code=status.HTTP_502_BAD_GATEWAY,
            code="provider_credential_error",
            message="Failed to decrypt configured provider credentials.",
        ) from exc


async def _enforce_monthly_quotas(session: AsyncSession, org: Organization) -> None:
    if org.monthly_token_quota is None and org.monthly_cost_quota_usd is None:
        return
    now = datetime.now(tz=UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    stmt = select(
        func.coalesce(func.sum(UsageRecord.total_tokens), 0),
        func.coalesce(func.sum(UsageRecord.estimated_cost), Decimal("0")),
    ).where(
        UsageRecord.organization_id == org.id,
        UsageRecord.created_at >= month_start,
    )
    row = (await session.execute(stmt)).one()
    used_tokens = int(row[0] or 0)
    used_cost = Decimal(str(row[1] or 0))
    if org.monthly_token_quota is not None and used_tokens >= org.monthly_token_quota:
        raise InferFlowError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="monthly_token_quota_exceeded",
            message="Organization monthly token quota has been reached.",
            retryable=False,
        )
    if org.monthly_cost_quota_usd is not None and used_cost >= org.monthly_cost_quota_usd:
        raise InferFlowError(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code="monthly_cost_quota_exceeded",
            message="Organization monthly cost quota has been reached.",
            retryable=False,
        )


def _load_candidate_models(
    models: list[ModelRecord],
    providers_by_id: dict[uuid.UUID, Provider],
    health_tracker: ModelHealthTracker,
) -> list[CandidateModel]:
    candidates: list[CandidateModel] = []
    for model in models:
        provider = providers_by_id.get(model.provider_id)
        if provider is None:
            continue
        candidates.append(
            CandidateModel(
                model_id=model.id,
                provider_id=provider.id,
                provider_type=provider.provider_type,
                provider_display_name=provider.display_name,
                provider_region=provider.region,
                provider_enabled=provider.enabled,
                provider_model_name=model.provider_model_name,
                display_name=model.display_name,
                model_family=model.model_family,
                capabilities=dict(model.capabilities or {}),
                context_window=model.context_window,
                max_output_tokens=model.max_output_tokens,
                input_price_per_1m=model.input_price_per_1m,
                output_price_per_1m=model.output_price_per_1m,
                currency=model.currency,
                pricing_source=model.pricing_source,
                pricing_verified=model.pricing_verified,
                quality_score=float(model.quality_score)
                if model.quality_score is not None
                else None,
                enabled=model.enabled,
                observation=health_tracker.get_observation(model.id),
            )
        )
    return candidates


async def _resolve_policy(
    repo: TenantRepository,
    requested_name: str | None,
) -> tuple[uuid.UUID | None, str, int, RoutingStrategy, RoutingPolicyConfig]:
    record: RoutingPolicy | None = None
    if requested_name:
        record = await repo.get_active_policy_by_name(requested_name)
        if record is None:
            raise InferFlowError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="routing_policy_not_found",
                message=f"Active routing policy '{requested_name}' was not found.",
            )
    else:
        record = await repo.get_active_policy_by_name("balanced")

    if record is None:
        return None, "balanced", 1, "balanced", RoutingPolicyConfig()

    strategy = cast(RoutingStrategy, record.strategy)
    config = RoutingPolicyConfig.model_validate(record.configuration or {})
    return record.id, record.name, record.version, strategy, config


def _build_provider_for_record(
    provider: Provider,
    *,
    settings: Settings,
    adapter_override: ProviderAdapter | None,
) -> ProviderAdapter:
    if adapter_override is not None:
        return adapter_override
    creds = _decrypt_provider_credentials(provider, settings=settings)
    return build_provider_adapter(
        ProviderConnectionConfig(
            provider_type=provider.provider_type,
            base_url=provider.base_url,
            credentials=creds,
            extra_config=dict(provider.extra_config or {}),
        ),
        settings=settings,
    )


async def execute_chat_completion(
    *,
    request_payload: ChatCompletionRequest,
    api_key: AuthenticatedAPIKey,
    request_id: str,
    idempotency_key: str | None,
    session: AsyncSession,
    settings: Settings,
    redis_client: Redis | None,
    health_tracker: ModelHealthTracker,
    metrics: MetricsRegistry | None = None,
    tracer: Tracer | None = None,
    adapter_factory_override: Any | None = None,
) -> tuple[ChatCompletionResponse, dict[str, str]]:
    """Run full non-streaming chat completion lifecycle with persistence and observability."""
    active_tracer = tracer or get_noop_tracer()
    start_time = time.perf_counter()

    if (
        request_payload.max_tokens is not None
        and request_payload.max_tokens > settings.max_output_tokens_limit
    ):
        raise InferFlowError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="max_tokens_exceeded",
            message=f"max_tokens exceeds server limit ({settings.max_output_tokens_limit}).",
        )

    org = (
        await session.execute(
            select(Organization).where(Organization.id == api_key.organization_id)
        )
    ).scalar_one_or_none()
    if org is None:
        raise InferFlowError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="organization_not_found",
            message="Organization not found.",
        )

    await _enforce_monthly_quotas(session, org)

    idem_record = None
    if idempotency_key:
        req_hash = compute_request_hash(request_payload.model_dump(mode="json"))
        idem_record, replay = await begin_idempotency(
            session,
            organization_id=org.id,
            endpoint="/v1/chat/completions",
            idempotency_key=idempotency_key,
            request_hash=req_hash,
            ttl_seconds=settings.idempotency_ttl_seconds,
        )
        if replay is not None:
            headers = dict(replay.response_headers)
            headers["X-Idempotent-Replay"] = "true"
            headers["X-Request-ID"] = request_id
            return ChatCompletionResponse.model_validate(replay.response_body), headers

    repo = TenantRepository(session, org.id)
    normalized_messages = _to_normalized_messages(request_payload)
    est_input_tokens = estimate_messages_tokens(normalized_messages)
    max_output = request_payload.max_tokens or 512

    policy_id, policy_name, policy_version, strategy, policy_config = await _resolve_policy(
        repo, request_payload.inferflow.routing_policy
    )

    models = list(await repo.list_models(enabled_only=False))
    providers = list(await repo.list_providers(enabled_only=False))
    providers_by_id = {p.id: p for p in providers}
    models_by_id = {m.id: m for m in models}
    candidates = _load_candidate_models(models, providers_by_id, health_tracker)

    allowed_models = request_payload.inferflow.allowed_models
    if request_payload.model != "auto":
        allowed_models = [request_payload.model]

    route_ctx = RoutingRequestContext(
        task_type=request_payload.inferflow.task_type,
        estimated_input_tokens=est_input_tokens,
        max_output_tokens=max_output,
        requires_streaming=False,
        requires_tools=bool(request_payload.tools),
        requires_json_mode=bool(
            request_payload.response_format
            and request_payload.response_format.get("type") == "json_object"
        ),
        allowed_providers=request_payload.inferflow.allowed_providers,
        allowed_models=allowed_models,
        max_cost_usd=request_payload.inferflow.max_cost,
        max_latency_ms=request_payload.inferflow.max_latency_ms,
        require_local_only=request_payload.inferflow.require_local_only,
        allowed_regions=request_payload.inferflow.allowed_regions,
    )

    route_start = time.perf_counter()
    with active_tracer.start_as_current_span("inferflow.routing"):
        decision = route_request(
            candidates=candidates,
            request_context=route_ctx,
            strategy=strategy,
            policy_config=policy_config,
            policy_name=policy_name,
            policy_version=policy_version,
            policy_id=policy_id,
        )

    used_agent = False
    if (
        settings.agent_routing_enabled or policy_config.allow_agent_assistance
    ) and request_payload.inferflow.use_agent:
        with active_tracer.start_as_current_span("inferflow.agent_routing"):
            outcome = await run_routing_advisor(
                decision=decision,
                task_type=route_ctx.task_type,
                estimated_input_tokens=route_ctx.estimated_input_tokens,
                max_output_tokens=route_ctx.max_output_tokens,
                requires_tools=route_ctx.requires_tools,
                requires_json_mode=route_ctx.requires_json_mode,
                timeout_seconds=settings.agent_routing_timeout_seconds,
                max_steps=settings.agent_routing_max_steps,
            )
            if outcome.used_agent:
                used_agent = True
                decision.used_agent = True
                decision.agent_note = outcome.note
                if outcome.selected_model_id != decision.selected_model_id:
                    old_primary = decision.selected_model_id
                    decision.selected_model_id = outcome.selected_model_id
                    winner_model = models_by_id.get(outcome.selected_model_id)
                    if winner_model is not None:
                        decision.selected_model_name = winner_model.provider_model_name
                    remaining = [
                        mid
                        for mid in [old_primary, *decision.fallback_model_ids]
                        if mid != outcome.selected_model_id
                    ]
                    decision.fallback_model_ids = remaining[: policy_config.max_fallbacks]
            else:
                decision.agent_note = outcome.note

    if metrics is not None:
        metrics.routing_duration_seconds.labels(
            strategy=strategy,
            used_agent=str(used_agent).lower(),
        ).observe(time.perf_counter() - route_start)

    primary_model = models_by_id[decision.selected_model_id]
    primary_provider = providers_by_id[primary_model.provider_id]

    exact_elig = check_exact_cache_eligibility(
        request_payload,
        globally_enabled=settings.exact_cache_enabled,
        org_enabled=org.exact_cache_enabled,
    )
    exact_cache = ExactCacheService(
        redis_client,
        ttl_seconds=settings.exact_cache_ttl_seconds,
        max_payload_bytes=settings.exact_cache_max_payload_bytes,
    )
    cache_status = "disabled" if exact_elig.reason == "cache_disabled" else "bypassed"
    namespace_version = "v1"
    exact_fingerprint: str | None = None

    if exact_elig.eligible:
        namespace_version = await exact_cache.get_namespace_version(org.id)
        exact_fingerprint = build_exact_cache_fingerprint(
            organization_id=org.id,
            provider_type=primary_provider.provider_type,
            model_id=str(primary_model.id),
            messages=[m.model_dump(exclude_none=True) for m in request_payload.messages],
            temperature=request_payload.temperature,
            top_p=request_payload.top_p,
            max_tokens=request_payload.max_tokens,
            seed=request_payload.seed,
            stop=_normalize_stop(request_payload.stop),
            response_format=request_payload.response_format,
            tools=request_payload.tools,
            prompt_version=request_payload.inferflow.prompt_version,
            policy_version=decision.policy_version,
            namespace_version=namespace_version,
        )
        with active_tracer.start_as_current_span("inferflow.cache.exact_lookup"):
            cached = await exact_cache.get(
                organization_id=org.id,
                fingerprint=exact_fingerprint,
                namespace_version=namespace_version,
            )
        if cached is not None:
            cache_status = "exact_hit"
            if metrics is not None:
                metrics.cache_requests_total.labels(cache_type="exact", outcome="hit").inc()
            gateway_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
            resp_obj = ChatCompletionResponse.model_validate(cached)
            resp_obj.inferflow.request_id = request_id
            resp_obj.inferflow.cache_status = "exact_hit"
            resp_obj.inferflow.attempt_count = 0
            resp_obj.inferflow.gateway_latency_ms = gateway_ms
            resp_obj.inferflow.provider_latency_ms = 0.0

            inf_req = InferenceRequest(
                organization_id=org.id,
                api_key_id=api_key.api_key_id,
                request_id=request_id,
                idempotency_key=idempotency_key,
                status="completed",
                task_type=route_ctx.task_type,
                routing_policy_id=policy_id,
                policy_version=policy_version,
                selected_model_id=primary_model.id,
                routing_explanation=decision.model_dump(mode="json"),
                cache_status="exact_hit",
                gateway_latency_ms=gateway_ms,
                provider_latency_ms=0.0,
                used_agent=used_agent,
                completed_at=datetime.now(tz=UTC),
            )
            session.add(inf_req)
            await session.flush()
            headers = _build_response_headers(resp_obj.inferflow)
            if idem_record is not None:
                await complete_idempotency(
                    session,
                    idem_record,
                    status_code=200,
                    response_body=resp_obj.model_dump(mode="json"),
                    response_headers=headers,
                )
            await session.commit()
            if metrics is not None:
                metrics.inference_requests_total.labels(
                    status="completed", strategy=strategy, cache_status="exact_hit"
                ).inc()
            return resp_obj, headers
        cache_status = "miss"
        if metrics is not None:
            metrics.cache_requests_total.labels(cache_type="exact", outcome="miss").inc()

    semantic_elig = check_semantic_cache_eligibility(
        request_payload,
        globally_enabled=settings.semantic_cache_enabled,
        org_enabled=org.semantic_cache_enabled,
        policy_allowed=policy_config.allow_semantic_cache,
    )
    semantic_cache = SemanticCacheService(
        embedding_model=settings.semantic_cache_embedding_model,
        embedding_dim=settings.semantic_cache_embedding_dim,
        default_threshold=(
            policy_config.semantic_cache_threshold
            if policy_config.semantic_cache_threshold is not None
            else settings.semantic_cache_similarity_threshold
        ),
        ttl_seconds=settings.semantic_cache_ttl_seconds,
    )
    if semantic_elig.eligible:
        with active_tracer.start_as_current_span("inferflow.cache.semantic_lookup"):
            sem_hit = await semantic_cache.lookup(
                session,
                organization_id=org.id,
                query_text=_extract_query_text(request_payload),
                model_family=primary_model.model_family,
                prompt_version=request_payload.inferflow.prompt_version,
                task_type=route_ctx.task_type,
                response_format=_response_format_key(request_payload.response_format),
            )
        if sem_hit is not None:
            if metrics is not None:
                metrics.cache_requests_total.labels(cache_type="semantic", outcome="hit").inc()
            gateway_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
            resp_obj = ChatCompletionResponse.model_validate(sem_hit.payload)
            resp_obj.inferflow.request_id = request_id
            resp_obj.inferflow.cache_status = "semantic_hit"
            resp_obj.inferflow.attempt_count = 0
            resp_obj.inferflow.gateway_latency_ms = gateway_ms
            resp_obj.inferflow.provider_latency_ms = 0.0
            resp_obj.inferflow.semantic_similarity = sem_hit.similarity

            inf_req = InferenceRequest(
                organization_id=org.id,
                api_key_id=api_key.api_key_id,
                request_id=request_id,
                idempotency_key=idempotency_key,
                status="completed",
                task_type=route_ctx.task_type,
                routing_policy_id=policy_id,
                policy_version=policy_version,
                selected_model_id=primary_model.id,
                routing_explanation=decision.model_dump(mode="json"),
                cache_status="semantic_hit",
                gateway_latency_ms=gateway_ms,
                provider_latency_ms=0.0,
                used_agent=used_agent,
                completed_at=datetime.now(tz=UTC),
            )
            session.add(inf_req)
            await session.flush()
            headers = _build_response_headers(resp_obj.inferflow)
            if idem_record is not None:
                await complete_idempotency(
                    session,
                    idem_record,
                    status_code=200,
                    response_body=resp_obj.model_dump(mode="json"),
                    response_headers=headers,
                )
            await session.commit()
            if metrics is not None:
                metrics.inference_requests_total.labels(
                    status="completed", strategy=strategy, cache_status="semantic_hit"
                ).inc()
            return resp_obj, headers
        if metrics is not None:
            metrics.cache_requests_total.labels(cache_type="semantic", outcome="miss").inc()

    # Persist metadata-first inference request row (no raw prompt/response content!).
    inf_req = InferenceRequest(
        organization_id=org.id,
        api_key_id=api_key.api_key_id,
        request_id=request_id,
        idempotency_key=idempotency_key,
        status="in_progress",
        task_type=route_ctx.task_type,
        routing_policy_id=policy_id,
        policy_version=policy_version,
        selected_model_id=primary_model.id,
        routing_explanation=decision.model_dump(mode="json"),
        cache_status=cache_status,
        used_agent=used_agent,
    )
    session.add(inf_req)
    await session.flush()

    execution_chain = [decision.selected_model_id, *decision.fallback_model_ids]
    attempt_counter = 0
    last_provider_error: ProviderError | None = None
    winning_model: ModelRecord | None = None
    winning_provider: Provider | None = None
    winning_response = None
    winning_attempt: InferenceAttempt | None = None
    winning_latency_ms = 0.0

    for candidate_id in execution_chain:
        model = models_by_id.get(candidate_id)
        if model is None:
            continue
        provider = providers_by_id.get(model.provider_id)
        if provider is None:
            continue

        override = adapter_factory_override(provider, model) if adapter_factory_override else None
        adapter = _build_provider_for_record(provider, settings=settings, adapter_override=override)
        provider_req = NormalizedChatRequest(
            model=model.provider_model_name,
            messages=normalized_messages,
            temperature=request_payload.temperature,
            top_p=request_payload.top_p,
            max_tokens=request_payload.max_tokens,
            seed=request_payload.seed,
            stop=_normalize_stop(request_payload.stop),
            response_format=request_payload.response_format,
            tools=request_payload.tools,
            tool_choice=request_payload.tool_choice,
            stream=False,
            request_id=request_id,
            timeout_seconds=settings.provider_timeout_seconds,
            connect_timeout_seconds=settings.provider_connect_timeout_seconds,
        )

        async def _record_retry_failure(
            _retry_idx: int,
            err: ProviderError,
            _model: ModelRecord = model,
            _provider: Provider = provider,
        ) -> None:
            nonlocal attempt_counter
            attempt_counter += 1
            session.add(
                InferenceAttempt(
                    inference_request_id=inf_req.id,
                    organization_id=org.id,
                    model_id=_model.id,
                    attempt_number=attempt_counter,
                    status="timeout" if err.code == "provider_timeout" else "failed",
                    provider_request_id=err.provider_request_id,
                    error_code=err.code,
                    completed_at=datetime.now(tz=UTC),
                )
            )
            await session.flush()
            health_tracker.record_failure(_model.id, error_code=err.code, retryable=err.retryable)
            if metrics is not None:
                metrics.provider_attempts_total.labels(
                    provider_type=_provider.provider_type,
                    outcome="failure",
                    error_code=err.code,
                ).inc()

        attempt_start = time.perf_counter()
        try:
            with active_tracer.start_as_current_span("inferflow.provider_attempt"):
                provider_resp, _ = await run_with_retry_and_timeout(
                    lambda ad=adapter, pr=provider_req: ad.chat_completion(pr),  # type: ignore[misc]
                    timeout_seconds=settings.provider_timeout_seconds,
                    max_retries=settings.provider_max_retries,
                    base_delay_seconds=settings.provider_retry_base_delay_seconds,
                    max_delay_seconds=settings.provider_retry_max_delay_seconds,
                    on_attempt_failure=_record_retry_failure,
                )
        except ProviderError as exc:
            last_provider_error = exc
            if not exc.retryable and exc.code not in {"provider_auth_failed"}:
                break
            continue

        winning_latency_ms = round((time.perf_counter() - attempt_start) * 1000.0, 3)
        attempt_counter += 1
        winning_attempt = InferenceAttempt(
            inference_request_id=inf_req.id,
            organization_id=org.id,
            model_id=model.id,
            attempt_number=attempt_counter,
            status="completed",
            provider_request_id=provider_resp.provider_request_id,
            provider_latency_ms=winning_latency_ms,
            completed_at=datetime.now(tz=UTC),
        )
        session.add(winning_attempt)
        await session.flush()
        health_tracker.record_success(model.id, winning_latency_ms)
        if metrics is not None:
            metrics.provider_attempts_total.labels(
                provider_type=provider.provider_type,
                outcome="success",
                error_code="none",
            ).inc()
            metrics.provider_latency_seconds.labels(
                provider_type=provider.provider_type,
                outcome="success",
            ).observe(winning_latency_ms / 1000.0)
        winning_model = model
        winning_provider = provider
        winning_response = provider_resp
        break

    if winning_response is None or winning_model is None or winning_provider is None:
        err = last_provider_error or ProviderError(
            code="provider_unavailable",
            message="All eligible providers failed to complete the request.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            retryable=True,
        )
        inf_req.status = "failed"
        inf_req.error_code = err.code
        inf_req.gateway_latency_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
        inf_req.completed_at = datetime.now(tz=UTC)
        if idem_record is not None:
            await fail_idempotency(session, idem_record)
        await session.commit()
        if metrics is not None:
            metrics.inference_requests_total.labels(
                status="failed", strategy=strategy, cache_status=cache_status
            ).inc()
        raise InferFlowError(
            status_code=err.status_code,
            code=err.code,
            message=err.message,
            retryable=err.retryable,
        )

    final_usage = finalize_usage(
        winning_response.usage,
        messages=normalized_messages,
        output_text=winning_response.content,
    )
    est_cost = estimate_cost_usd(
        input_tokens=final_usage.input_tokens,
        output_tokens=final_usage.output_tokens,
        input_price_per_1m=winning_model.input_price_per_1m,
        output_price_per_1m=winning_model.output_price_per_1m,
    )
    usage_record = UsageRecord(
        inference_request_id=inf_req.id,
        inference_attempt_id=winning_attempt.id if winning_attempt else None,
        organization_id=org.id,
        input_tokens=final_usage.input_tokens,
        output_tokens=final_usage.output_tokens,
        total_tokens=final_usage.total_tokens,
        usage_source=final_usage.source,
        estimated_cost=est_cost,
        actual_cost=None,
        currency=winning_model.currency,
        pricing_snapshot=build_pricing_snapshot(winning_model),
    )
    session.add(usage_record)

    gateway_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
    inf_req.status = "completed"
    inf_req.selected_model_id = winning_model.id
    inf_req.gateway_latency_ms = gateway_ms
    inf_req.provider_latency_ms = winning_latency_ms
    inf_req.completed_at = datetime.now(tz=UTC)

    meta = InferFlowResponseMeta(
        request_id=request_id,
        selected_model_id=str(winning_model.id),
        selected_model_name=winning_model.provider_model_name,
        provider_type=winning_provider.provider_type,
        cache_status=cache_status,
        routing_policy=policy_name,
        routing_policy_version=policy_version,
        attempt_count=attempt_counter,
        usage_source=final_usage.source,
        estimated_cost_usd=float(est_cost) if est_cost is not None else None,
        gateway_latency_ms=gateway_ms,
        provider_latency_ms=winning_latency_ms,
        used_agent=used_agent,
    )
    resp_obj = ChatCompletionResponse(
        id=f"chatcmpl-{request_id}",
        created=int(datetime.now(tz=UTC).timestamp()),
        model=winning_model.provider_model_name,
        choices=[
            CompletionChoice(
                index=0,
                message=CompletionChoiceMessage(
                    content=winning_response.content,
                    tool_calls=winning_response.tool_calls,
                ),
                finish_reason=winning_response.finish_reason,
            )
        ],
        usage=CompletionUsage(
            prompt_tokens=final_usage.input_tokens,
            completion_tokens=final_usage.output_tokens,
            total_tokens=final_usage.total_tokens,
        ),
        inferflow=meta,
    )
    headers = _build_response_headers(meta)

    if exact_elig.eligible and exact_fingerprint is not None:
        await exact_cache.set(
            organization_id=org.id,
            fingerprint=exact_fingerprint,
            namespace_version=namespace_version,
            payload=resp_obj.model_dump(mode="json"),
            model_id=winning_model.id,
            prompt_version=request_payload.inferflow.prompt_version,
            session=session,
        )

    if semantic_elig.eligible:
        await semantic_cache.store(
            session,
            organization_id=org.id,
            query_text=_extract_query_text(request_payload),
            model_id=winning_model.id,
            model_family=winning_model.model_family,
            prompt_version=request_payload.inferflow.prompt_version,
            task_type=route_ctx.task_type,
            response_format=_response_format_key(request_payload.response_format),
            response_payload=resp_obj.model_dump(mode="json"),
        )

    if idem_record is not None:
        await complete_idempotency(
            session,
            idem_record,
            status_code=200,
            response_body=resp_obj.model_dump(mode="json"),
            response_headers=headers,
        )

    await session.commit()

    if metrics is not None:
        metrics.inference_requests_total.labels(
            status="completed", strategy=strategy, cache_status=cache_status
        ).inc()
        if final_usage.input_tokens:
            metrics.tokens_total.labels(direction="input", usage_source=final_usage.source).inc(
                final_usage.input_tokens
            )
        if final_usage.output_tokens:
            metrics.tokens_total.labels(direction="output", usage_source=final_usage.source).inc(
                final_usage.output_tokens
            )
        if est_cost is not None:
            metrics.estimated_cost_total.labels(usage_source=final_usage.source).inc(
                float(est_cost)
            )

    return resp_obj, headers


async def prepare_streaming_completion(
    *,
    request_payload: ChatCompletionRequest,
    api_key: AuthenticatedAPIKey,
    request_id: str,
    session_factory: Any,
    settings: Settings,
    health_tracker: ModelHealthTracker,
    metrics: MetricsRegistry | None = None,
    adapter_factory_override: Any | None = None,
) -> tuple[AsyncIterator[str], dict[str, str]]:
    """Route and return an SSE byte-string async iterator with post-stream persistence.

    No automatic retry/failover occurs after partial content has been streamed to avoid
    duplicated or inconsistent output (per API_SPEC.md).
    """
    start_time = time.perf_counter()
    if (
        request_payload.max_tokens is not None
        and request_payload.max_tokens > settings.max_output_tokens_limit
    ):
        raise InferFlowError(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="max_tokens_exceeded",
            message=f"max_tokens exceeds server limit ({settings.max_output_tokens_limit}).",
        )

    async with session_factory() as setup_session:
        org = (
            await setup_session.execute(
                select(Organization).where(Organization.id == api_key.organization_id)
            )
        ).scalar_one_or_none()
        if org is None:
            raise InferFlowError(
                status_code=status.HTTP_404_NOT_FOUND,
                code="organization_not_found",
                message="Organization not found.",
            )
        await _enforce_monthly_quotas(setup_session, org)

        repo = TenantRepository(setup_session, org.id)
        normalized_messages = _to_normalized_messages(request_payload)
        est_input_tokens = estimate_messages_tokens(normalized_messages)
        max_output = request_payload.max_tokens or 512

        policy_id, policy_name, policy_version, strategy, policy_config = await _resolve_policy(
            repo, request_payload.inferflow.routing_policy
        )
        models = list(await repo.list_models(enabled_only=False))
        providers = list(await repo.list_providers(enabled_only=False))
        providers_by_id = {p.id: p for p in providers}
        models_by_id = {m.id: m for m in models}
        candidates = _load_candidate_models(models, providers_by_id, health_tracker)

        allowed_models = request_payload.inferflow.allowed_models
        if request_payload.model != "auto":
            allowed_models = [request_payload.model]

        route_ctx = RoutingRequestContext(
            task_type=request_payload.inferflow.task_type,
            estimated_input_tokens=est_input_tokens,
            max_output_tokens=max_output,
            requires_streaming=True,
            requires_tools=bool(request_payload.tools),
            requires_json_mode=bool(
                request_payload.response_format
                and request_payload.response_format.get("type") == "json_object"
            ),
            allowed_providers=request_payload.inferflow.allowed_providers,
            allowed_models=allowed_models,
            max_cost_usd=request_payload.inferflow.max_cost,
            max_latency_ms=request_payload.inferflow.max_latency_ms,
            require_local_only=request_payload.inferflow.require_local_only,
            allowed_regions=request_payload.inferflow.allowed_regions,
        )
        decision = route_request(
            candidates=candidates,
            request_context=route_ctx,
            strategy=strategy,
            policy_config=policy_config,
            policy_name=policy_name,
            policy_version=policy_version,
            policy_id=policy_id,
        )
        model = models_by_id[decision.selected_model_id]
        provider = providers_by_id[model.provider_id]
        override = adapter_factory_override(provider, model) if adapter_factory_override else None
        adapter = _build_provider_for_record(provider, settings=settings, adapter_override=override)
        pricing_snapshot = build_pricing_snapshot(model)

        inf_req = InferenceRequest(
            organization_id=org.id,
            api_key_id=api_key.api_key_id,
            request_id=request_id,
            status="in_progress",
            task_type=route_ctx.task_type,
            routing_policy_id=policy_id,
            policy_version=policy_version,
            selected_model_id=model.id,
            routing_explanation=decision.model_dump(mode="json"),
            cache_status="bypassed",
            used_agent=False,
        )
        setup_session.add(inf_req)
        await setup_session.commit()
        inf_req_id = inf_req.id

    provider_req = NormalizedChatRequest(
        model=model.provider_model_name,
        messages=normalized_messages,
        temperature=request_payload.temperature,
        top_p=request_payload.top_p,
        max_tokens=request_payload.max_tokens,
        seed=request_payload.seed,
        stop=_normalize_stop(request_payload.stop),
        response_format=request_payload.response_format,
        tools=request_payload.tools,
        tool_choice=request_payload.tool_choice,
        stream=True,
        request_id=request_id,
        timeout_seconds=settings.provider_timeout_seconds,
        connect_timeout_seconds=settings.provider_connect_timeout_seconds,
    )

    headers = {
        "X-Request-ID": request_id,
        "X-InferFlow-Model-ID": str(model.id),
        "X-InferFlow-Cache-Status": "bypassed",
        "X-InferFlow-Policy-Version": str(policy_version),
        "X-InferFlow-Attempt-Count": "1",
        "Cache-Control": "no-cache",
        "X-Accel-Buffering": "no",
    }

    async def _sse_generator() -> AsyncIterator[str]:
        collected_text: list[str] = []
        reported_usage: NormalizedUsage | None = None
        provider_req_id: str | None = None
        final_status = "completed"
        error_code: str | None = None
        stream_start = time.perf_counter()

        try:
            async with asyncio.timeout(settings.max_stream_duration_seconds):
                async for chunk in adapter.stream_chat_completion(provider_req):
                    if chunk.provider_request_id:
                        provider_req_id = chunk.provider_request_id
                    if chunk.usage is not None:
                        reported_usage = chunk.usage
                    if chunk.delta_content:
                        collected_text.append(chunk.delta_content)
                    payload = {
                        "id": f"chatcmpl-{request_id}",
                        "object": "chat.completion.chunk",
                        "created": int(datetime.now(tz=UTC).timestamp()),
                        "model": chunk.model or model.provider_model_name,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"content": chunk.delta_content}
                                if chunk.delta_content
                                else {},
                                "finish_reason": chunk.finish_reason,
                            }
                        ],
                    }
                    if chunk.usage is not None:
                        payload["usage"] = {
                            "prompt_tokens": chunk.usage.input_tokens,
                            "completion_tokens": chunk.usage.output_tokens,
                            "total_tokens": chunk.usage.total_tokens,
                        }
                        payload["inferflow"] = {"usage_source": chunk.usage.source}
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"
        except asyncio.CancelledError:
            final_status = "cancelled"
            error_code = "client_disconnected"
            raise
        except TimeoutError:
            final_status = "failed"
            error_code = "stream_timeout"
            health_tracker.record_failure(model.id, error_code=error_code, retryable=True)
            err_body = build_error_payload(
                code=error_code,
                message="Stream exceeded maximum configured duration.",
                request_id=request_id,
                retryable=True,
            )
            yield f"data: {json.dumps(err_body)}\n\n"
            yield "data: [DONE]\n\n"
        except ProviderError as exc:
            final_status = "failed"
            error_code = exc.code
            health_tracker.record_failure(model.id, error_code=exc.code, retryable=exc.retryable)
            err_body = build_error_payload(
                code=exc.code,
                message=exc.message,
                request_id=request_id,
                retryable=exc.retryable,
            )
            yield f"data: {json.dumps(err_body)}\n\n"
            yield "data: [DONE]\n\n"
        finally:
            provider_ms = round((time.perf_counter() - stream_start) * 1000.0, 3)
            gateway_ms = round((time.perf_counter() - start_time) * 1000.0, 3)
            if final_status == "completed":
                health_tracker.record_success(model.id, provider_ms)
            usage = finalize_usage(
                reported_usage or NormalizedUsage(source="unknown"),
                messages=normalized_messages,
                output_text="".join(collected_text),
            )
            est_cost = estimate_cost_usd(
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                input_price_per_1m=model.input_price_per_1m,
                output_price_per_1m=model.output_price_per_1m,
            )
            try:
                async with session_factory() as end_session:
                    req_row = (
                        await end_session.execute(
                            select(InferenceRequest).where(InferenceRequest.id == inf_req_id)
                        )
                    ).scalar_one_or_none()
                    if req_row is not None:
                        req_row.status = final_status
                        req_row.error_code = error_code
                        req_row.gateway_latency_ms = gateway_ms
                        req_row.provider_latency_ms = provider_ms
                        req_row.completed_at = datetime.now(tz=UTC)
                    attempt = InferenceAttempt(
                        inference_request_id=inf_req_id,
                        organization_id=org.id,
                        model_id=model.id,
                        attempt_number=1,
                        status=final_status,
                        provider_request_id=provider_req_id,
                        provider_latency_ms=provider_ms,
                        error_code=error_code,
                        completed_at=datetime.now(tz=UTC),
                    )
                    end_session.add(attempt)
                    await end_session.flush()
                    end_session.add(
                        UsageRecord(
                            inference_request_id=inf_req_id,
                            inference_attempt_id=attempt.id,
                            organization_id=org.id,
                            input_tokens=usage.input_tokens,
                            output_tokens=usage.output_tokens,
                            total_tokens=usage.total_tokens,
                            usage_source=usage.source,
                            estimated_cost=est_cost,
                            actual_cost=None,
                            currency=model.currency,
                            pricing_snapshot=pricing_snapshot,
                        )
                    )
                    await end_session.commit()
            except Exception as exc:
                logger.warning(
                    "Failed to persist streaming completion metadata",
                    extra={"error_type": type(exc).__name__, "request_id": request_id},
                )
            if metrics is not None:
                metrics.inference_requests_total.labels(
                    status=final_status, strategy=strategy, cache_status="bypassed"
                ).inc()

    return _sse_generator(), headers
