"""Provider adapter factory isolating instantiation and SSRF enforcement."""

from __future__ import annotations

from fastapi import status

from app.core.config import Settings
from app.core.errors import InferFlowError
from app.core.security import UnsafeURLError, validate_outbound_url
from app.services.providers.base import ProviderAdapter, ProviderConnectionConfig
from app.services.providers.gemini import DEFAULT_GEMINI_BASE_URL, GeminiAdapter
from app.services.providers.mock import MockProviderAdapter
from app.services.providers.ollama import DEFAULT_OLLAMA_BASE_URL, OllamaAdapter
from app.services.providers.openai_compat import OpenAICompatibleAdapter
from app.services.providers.openrouter import DEFAULT_OPENROUTER_BASE_URL, OpenRouterAdapter


def build_provider_adapter(
    config: ProviderConnectionConfig,
    *,
    settings: Settings,
) -> ProviderAdapter:
    """Instantiate a typed ProviderAdapter after validating URL safety."""
    ptype = config.provider_type
    if ptype == "mock":
        if not settings.enable_mock_provider:
            raise InferFlowError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="mock_provider_disabled",
                message="Mock provider is disabled in this environment.",
            )
        return MockProviderAdapter()

    allow_loopback = ptype == "ollama" and settings.allow_local_ollama

    def _safe_url(raw: str) -> str:
        try:
            return validate_outbound_url(
                raw,
                allow_private=settings.allow_private_provider_urls,
                allow_loopback=allow_loopback,
            )
        except UnsafeURLError as exc:
            raise InferFlowError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="unsafe_provider_url",
                message=str(exc),
            ) from exc

    api_key = str(config.credentials.get("api_key") or "").strip()

    if ptype == "openai_compatible":
        if not config.base_url:
            raise InferFlowError(
                status_code=status.HTTP_400_BAD_REQUEST,
                code="missing_base_url",
                message="OpenAI-compatible provider requires base_url.",
            )
        return OpenAICompatibleAdapter(
            base_url=_safe_url(config.base_url),
            api_key=api_key or None,
        )

    if ptype == "openrouter":
        if not api_key:
            raise InferFlowError(
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="provider_auth_failed",
                message="OpenRouter provider is missing credentials.",
            )
        return OpenRouterAdapter(
            api_key=api_key,
            base_url=_safe_url(config.base_url or DEFAULT_OPENROUTER_BASE_URL),
            http_referer=str(config.extra_config.get("http_referer") or "") or None,
            app_title=str(config.extra_config.get("app_title") or "InferFlow"),
        )

    if ptype == "gemini":
        if not api_key:
            raise InferFlowError(
                status_code=status.HTTP_502_BAD_GATEWAY,
                code="provider_auth_failed",
                message="Gemini provider is missing credentials.",
            )
        return GeminiAdapter(
            api_key=api_key,
            base_url=_safe_url(config.base_url or DEFAULT_GEMINI_BASE_URL),
        )

    if ptype == "ollama":
        return OllamaAdapter(base_url=_safe_url(config.base_url or DEFAULT_OLLAMA_BASE_URL))

    raise InferFlowError(
        status_code=status.HTTP_400_BAD_REQUEST,
        code="unsupported_provider_type",
        message=f"Unsupported provider type: {ptype}",
    )
