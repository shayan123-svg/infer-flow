"""Isolated OpenRouter adapter wrapping OpenAI-compatible protocol."""

from __future__ import annotations

import httpx

from app.services.providers.openai_compat import OpenAICompatibleAdapter

DEFAULT_OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class OpenRouterAdapter(OpenAICompatibleAdapter):
    """OpenRouter-specific adapter keeping OpenRouter headers and base URL isolated."""

    provider_type = "openrouter"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str | None = None,
        http_referer: str | None = None,
        app_title: str = "InferFlow",
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        headers: dict[str, str] = {"X-Title": app_title}
        if http_referer:
            headers["HTTP-Referer"] = http_referer
        super().__init__(
            base_url=base_url or DEFAULT_OPENROUTER_BASE_URL,
            api_key=api_key,
            extra_headers=headers,
            http_client=http_client,
        )
