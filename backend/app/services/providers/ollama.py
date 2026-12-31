"""Optional local Ollama adapter (/api/chat, non-streaming and NDJSON streaming)."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx
from fastapi import status

from app.services.providers.base import (
    NormalizedChatRequest,
    NormalizedChatResponse,
    NormalizedStreamChunk,
    NormalizedUsage,
)
from app.services.providers.errors import ProviderError, classify_http_status

DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"


def _parse_ollama_usage(data: dict[str, Any]) -> NormalizedUsage:
    in_tok = data.get("prompt_eval_count")
    out_tok = data.get("eval_count")
    if isinstance(in_tok, int) or isinstance(out_tok, int):
        return NormalizedUsage(
            input_tokens=in_tok if isinstance(in_tok, int) else None,
            output_tokens=out_tok if isinstance(out_tok, int) else None,
            total_tokens=(in_tok or 0) + (out_tok or 0),
            source="provider_reported",
        )
    return NormalizedUsage(source="unknown")


class OllamaAdapter:
    """Local Ollama adapter speaking /api/chat."""

    provider_type = "ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = (base_url or DEFAULT_OLLAMA_BASE_URL).rstrip("/")
        self._injected_client = http_client

    def _build_payload(self, request: NormalizedChatRequest, *, stream: bool) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": stream,
        }
        options: dict[str, Any] = {}
        if request.temperature is not None:
            options["temperature"] = request.temperature
        if request.top_p is not None:
            options["top_p"] = request.top_p
        if request.max_tokens is not None:
            options["num_predict"] = request.max_tokens
        if request.seed is not None:
            options["seed"] = request.seed
        if request.stop is not None:
            options["stop"] = request.stop
        if options:
            payload["options"] = options
        return payload

    async def chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> NormalizedChatResponse:
        url = f"{self.base_url}/api/chat"
        payload = self._build_payload(request, stream=False)
        timeout = httpx.Timeout(request.timeout_seconds, connect=request.connect_timeout_seconds)

        try:
            if self._injected_client is not None:
                resp = await self._injected_client.post(url, json=payload, timeout=timeout)
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.post(url, json=payload)
        except httpx.TimeoutException as exc:
            raise ProviderError(
                code="provider_timeout",
                message="Local Ollama did not respond within the configured timeout.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(
                code="provider_connection_error",
                message="Unable to connect to local Ollama.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                retryable=True,
            ) from exc

        if resp.status_code >= 400:
            raise classify_http_status(resp.status_code)

        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderError(
                code="provider_malformed_response",
                message="Ollama returned invalid JSON.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                retryable=False,
            ) from exc

        message = data.get("message") if isinstance(data, dict) else None
        content = message.get("content", "") if isinstance(message, dict) else ""
        return NormalizedChatResponse(
            content=str(content),
            model=str(data.get("model") or request.model),
            finish_reason="stop" if data.get("done") else None,
            usage=_parse_ollama_usage(data),
        )

    async def stream_chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> AsyncIterator[NormalizedStreamChunk]:
        url = f"{self.base_url}/api/chat"
        payload = self._build_payload(request, stream=True)
        timeout = httpx.Timeout(request.timeout_seconds, connect=request.connect_timeout_seconds)

        async def _consume(client: httpx.AsyncClient) -> AsyncIterator[NormalizedStreamChunk]:
            async with client.stream("POST", url, json=payload) as resp:
                if resp.status_code >= 400:
                    raise classify_http_status(resp.status_code)
                async for line in resp.aiter_lines():
                    stripped = line.strip()
                    if not stripped:
                        continue
                    try:
                        event = json.loads(stripped)
                    except ValueError as exc:
                        raise ProviderError(
                            code="provider_malformed_response",
                            message="Ollama emitted malformed streaming JSON.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            retryable=False,
                        ) from exc
                    message = event.get("message") or {}
                    piece = message.get("content", "") if isinstance(message, dict) else ""
                    done = bool(event.get("done"))
                    usage = _parse_ollama_usage(event) if done else None
                    yield NormalizedStreamChunk(
                        delta_content=str(piece),
                        finish_reason="stop" if done else None,
                        usage=usage,
                        model=str(event.get("model") or request.model),
                    )

        try:
            if self._injected_client is not None:
                async for chunk in _consume(self._injected_client):
                    yield chunk
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    async for chunk in _consume(client):
                        yield chunk
        except httpx.TimeoutException as exc:
            raise ProviderError(
                code="provider_timeout",
                message="Local Ollama stream timed out.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(
                code="provider_connection_error",
                message="Unable to connect to local Ollama stream.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                retryable=True,
            ) from exc

    async def health_check(self, *, timeout_seconds: float = 5.0) -> bool:
        url = f"{self.base_url}/api/tags"
        timeout = httpx.Timeout(timeout_seconds)
        try:
            if self._injected_client is not None:
                resp = await self._injected_client.get(url, timeout=timeout)
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(url)
            return resp.status_code < 400
        except httpx.RequestError:
            return False
