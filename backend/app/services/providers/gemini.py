"""Isolated Google Gemini REST adapter using header auth (no key in URLs)."""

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

DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"


def _parse_gemini_usage(raw: Any) -> NormalizedUsage:
    if not isinstance(raw, dict):
        return NormalizedUsage(source="unknown")
    in_tok = raw.get("promptTokenCount")
    out_tok = raw.get("candidatesTokenCount")
    total_tok = raw.get("totalTokenCount")
    if isinstance(in_tok, int) or isinstance(out_tok, int):
        resolved_total = total_tok if isinstance(total_tok, int) else (in_tok or 0) + (out_tok or 0)
        return NormalizedUsage(
            input_tokens=in_tok if isinstance(in_tok, int) else None,
            output_tokens=out_tok if isinstance(out_tok, int) else None,
            total_tokens=resolved_total,
            source="provider_reported",
        )
    return NormalizedUsage(source="unknown")


def _extract_gemini_text(data: dict[str, Any]) -> tuple[str, str | None]:
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        return "", None
    first = candidates[0]
    content = first.get("content") or {}
    parts = content.get("parts") if isinstance(content, dict) else []
    text = "".join(
        str(p.get("text", "")) for p in (parts or []) if isinstance(p, dict) and "text" in p
    )
    finish = first.get("finishReason")
    return text, str(finish).lower() if isinstance(finish, str) else None


class GeminiAdapter:
    """Google Gemini Generative Language REST adapter with isolated schema mapping."""

    provider_type = "gemini"

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.api_key = api_key
        self.base_url = (base_url or DEFAULT_GEMINI_BASE_URL).rstrip("/")
        self._injected_client = http_client

    def _headers(self, request: NormalizedChatRequest | None = None) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        if request is not None and request.request_id:
            headers["X-Request-ID"] = request.request_id
        return headers

    def _build_payload(self, request: NormalizedChatRequest) -> dict[str, Any]:
        system_parts: list[dict[str, str]] = []
        contents: list[dict[str, Any]] = []
        for msg in request.messages:
            if msg.role == "system":
                system_parts.append({"text": msg.content})
            else:
                role = "model" if msg.role == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": msg.content}]})

        payload: dict[str, Any] = {"contents": contents}
        if system_parts:
            payload["systemInstruction"] = {"parts": system_parts}

        gen_config: dict[str, Any] = {}
        if request.temperature is not None:
            gen_config["temperature"] = request.temperature
        if request.top_p is not None:
            gen_config["topP"] = request.top_p
        if request.max_tokens is not None:
            gen_config["maxOutputTokens"] = request.max_tokens
        if request.stop is not None:
            gen_config["stopSequences"] = request.stop
        if gen_config:
            payload["generationConfig"] = gen_config
        return payload

    async def chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> NormalizedChatResponse:
        url = f"{self.base_url}/models/{request.model}:generateContent"
        payload = self._build_payload(request)
        headers = self._headers(request)
        timeout = httpx.Timeout(request.timeout_seconds, connect=request.connect_timeout_seconds)

        try:
            if self._injected_client is not None:
                resp = await self._injected_client.post(
                    url, json=payload, headers=headers, timeout=timeout
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            raise ProviderError(
                code="provider_timeout",
                message="The selected provider did not respond within the configured timeout.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(
                code="provider_connection_error",
                message="Unable to reach the upstream provider.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                retryable=True,
            ) from exc

        req_id = resp.headers.get("x-request-id")
        if resp.status_code >= 400:
            raise classify_http_status(resp.status_code, provider_request_id=req_id)

        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderError(
                code="provider_malformed_response",
                message="Upstream provider returned invalid JSON.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                retryable=False,
                provider_request_id=req_id,
            ) from exc

        if not isinstance(data, dict) or not data.get("candidates"):
            raise ProviderError(
                code="provider_malformed_response",
                message="Upstream provider response is missing candidates.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                retryable=False,
                provider_request_id=req_id,
            )

        text, finish = _extract_gemini_text(data)
        return NormalizedChatResponse(
            content=text,
            model=request.model,
            finish_reason=finish or "stop",
            provider_request_id=req_id,
            usage=_parse_gemini_usage(data.get("usageMetadata")),
        )

    async def stream_chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> AsyncIterator[NormalizedStreamChunk]:
        url = f"{self.base_url}/models/{request.model}:streamGenerateContent"
        payload = self._build_payload(request)
        headers = self._headers(request)
        timeout = httpx.Timeout(request.timeout_seconds, connect=request.connect_timeout_seconds)

        async def _consume(client: httpx.AsyncClient) -> AsyncIterator[NormalizedStreamChunk]:
            async with client.stream(
                "POST", url, params={"alt": "sse"}, json=payload, headers=headers
            ) as resp:
                req_id = resp.headers.get("x-request-id")
                if resp.status_code >= 400:
                    raise classify_http_status(resp.status_code, provider_request_id=req_id)
                async for line in resp.aiter_lines():
                    stripped = line.strip()
                    if not stripped or not stripped.startswith("data:"):
                        continue
                    raw = stripped[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        event = json.loads(raw)
                    except ValueError as exc:
                        raise ProviderError(
                            code="provider_malformed_response",
                            message="Upstream provider emitted malformed streaming data.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            retryable=False,
                            provider_request_id=req_id,
                        ) from exc
                    if not isinstance(event, dict):
                        continue
                    text, finish = _extract_gemini_text(event)
                    usage = (
                        _parse_gemini_usage(event.get("usageMetadata"))
                        if event.get("usageMetadata")
                        else None
                    )
                    yield NormalizedStreamChunk(
                        delta_content=text,
                        finish_reason=finish,
                        provider_request_id=req_id,
                        usage=usage,
                        model=request.model,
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
                message="The selected provider stream timed out.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                retryable=True,
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderError(
                code="provider_connection_error",
                message="Unable to reach the upstream provider stream.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                retryable=True,
            ) from exc

    async def health_check(self, *, timeout_seconds: float = 5.0) -> bool:
        url = f"{self.base_url}/models"
        timeout = httpx.Timeout(timeout_seconds)
        try:
            if self._injected_client is not None:
                resp = await self._injected_client.get(
                    url, headers=self._headers(), timeout=timeout
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(url, headers=self._headers())
            return resp.status_code < 400
        except httpx.RequestError:
            return False
