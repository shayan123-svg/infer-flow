"""OpenAI-compatible HTTP provider adapter (non-streaming and SSE streaming)."""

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


def _parse_usage(raw_usage: Any) -> NormalizedUsage:
    if not isinstance(raw_usage, dict):
        return NormalizedUsage(source="unknown")
    in_tok = raw_usage.get("prompt_tokens")
    out_tok = raw_usage.get("completion_tokens")
    total_tok = raw_usage.get("total_tokens")
    if isinstance(in_tok, int) or isinstance(out_tok, int):
        resolved_total = total_tok if isinstance(total_tok, int) else (in_tok or 0) + (out_tok or 0)
        return NormalizedUsage(
            input_tokens=in_tok if isinstance(in_tok, int) else None,
            output_tokens=out_tok if isinstance(out_tok, int) else None,
            total_tokens=resolved_total,
            source="provider_reported",
        )
    return NormalizedUsage(source="unknown")


class OpenAICompatibleAdapter:
    """Async adapter targeting any OpenAI-compatible /chat/completions endpoint."""

    provider_type: str = "openai_compatible"

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None = None,
        extra_headers: dict[str, str] | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.extra_headers = dict(extra_headers or {})
        self._injected_client = http_client

    def _headers(self, request: NormalizedChatRequest | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"Content-Type": "application/json"}
        headers.update(self.extra_headers)
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        if request is not None and request.request_id:
            headers["X-Request-ID"] = request.request_id
        return headers

    def _build_payload(self, request: NormalizedChatRequest, *, stream: bool) -> dict[str, Any]:
        messages: list[dict[str, Any]] = []
        for msg in request.messages:
            item: dict[str, Any] = {"role": msg.role, "content": msg.content}
            if msg.name:
                item["name"] = msg.name
            if msg.tool_call_id:
                item["tool_call_id"] = msg.tool_call_id
            if msg.tool_calls is not None:
                item["tool_calls"] = msg.tool_calls
            messages.append(item)

        payload: dict[str, Any] = {
            "model": request.model,
            "messages": messages,
            "stream": stream,
        }
        if stream:
            payload["stream_options"] = {"include_usage": True}
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.top_p is not None:
            payload["top_p"] = request.top_p
        if request.max_tokens is not None:
            payload["max_tokens"] = request.max_tokens
        if request.seed is not None:
            payload["seed"] = request.seed
        if request.stop is not None:
            payload["stop"] = request.stop
        if request.response_format is not None:
            payload["response_format"] = request.response_format
        if request.tools is not None:
            payload["tools"] = request.tools
        if request.tool_choice is not None:
            payload["tool_choice"] = request.tool_choice
        return payload

    def _timeout(self, request: NormalizedChatRequest) -> httpx.Timeout:
        return httpx.Timeout(
            timeout=request.timeout_seconds,
            connect=request.connect_timeout_seconds,
        )

    async def chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> NormalizedChatResponse:
        url = f"{self.base_url}/chat/completions"
        payload = self._build_payload(request, stream=False)
        headers = self._headers(request)
        timeout = self._timeout(request)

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

        provider_req_id = resp.headers.get("x-request-id")
        if resp.status_code >= 400:
            raise classify_http_status(resp.status_code, provider_request_id=provider_req_id)

        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderError(
                code="provider_malformed_response",
                message="Upstream provider returned invalid JSON.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                retryable=False,
                provider_request_id=provider_req_id,
            ) from exc

        choices = data.get("choices") if isinstance(data, dict) else None
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderError(
                code="provider_malformed_response",
                message="Upstream provider response is missing choices.",
                status_code=status.HTTP_502_BAD_GATEWAY,
                retryable=False,
                provider_request_id=provider_req_id,
            )

        first = choices[0]
        message = first.get("message") or {}
        raw_content = message.get("content") if isinstance(message, dict) else None
        content = raw_content if isinstance(raw_content, str) else ""
        tool_calls = message.get("tool_calls") if isinstance(message, dict) else None
        return NormalizedChatResponse(
            content=content,
            model=str(data.get("model") or request.model),
            finish_reason=first.get("finish_reason") or "stop",
            provider_request_id=str(data.get("id") or provider_req_id or "") or None,
            usage=_parse_usage(data.get("usage")),
            tool_calls=tool_calls if isinstance(tool_calls, list) else None,
        )

    async def stream_chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> AsyncIterator[NormalizedStreamChunk]:
        url = f"{self.base_url}/chat/completions"
        payload = self._build_payload(request, stream=True)
        headers = self._headers(request)
        timeout = self._timeout(request)

        async def _consume(client: httpx.AsyncClient) -> AsyncIterator[NormalizedStreamChunk]:
            async with client.stream("POST", url, json=payload, headers=headers) as resp:
                provider_req_id = resp.headers.get("x-request-id")
                if resp.status_code >= 400:
                    raise classify_http_status(
                        resp.status_code, provider_request_id=provider_req_id
                    )
                async for line in resp.aiter_lines():
                    stripped = line.strip()
                    if not stripped or not stripped.startswith("data:"):
                        continue
                    raw_data = stripped[5:].strip()
                    if raw_data == "[DONE]":
                        break
                    try:
                        event = json.loads(raw_data)
                    except ValueError as exc:
                        raise ProviderError(
                            code="provider_malformed_response",
                            message="Upstream provider emitted malformed streaming data.",
                            status_code=status.HTTP_502_BAD_GATEWAY,
                            retryable=False,
                            provider_request_id=provider_req_id,
                        ) from exc
                    if not isinstance(event, dict):
                        continue
                    usage = _parse_usage(event.get("usage")) if event.get("usage") else None
                    event_id = str(event.get("id") or provider_req_id or "") or None
                    event_model = str(event.get("model") or request.model)
                    choices = event.get("choices") or []
                    if choices and isinstance(choices[0], dict):
                        first = choices[0]
                        delta = first.get("delta") or {}
                        piece = delta.get("content") if isinstance(delta, dict) else ""
                        yield NormalizedStreamChunk(
                            delta_content=piece if isinstance(piece, str) else "",
                            finish_reason=first.get("finish_reason"),
                            provider_request_id=event_id,
                            usage=usage,
                            model=event_model,
                        )
                    elif usage is not None:
                        yield NormalizedStreamChunk(
                            delta_content="",
                            finish_reason=None,
                            provider_request_id=event_id,
                            usage=usage,
                            model=event_model,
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
        headers = self._headers()
        try:
            if self._injected_client is not None:
                resp = await self._injected_client.get(url, headers=headers, timeout=timeout)
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.get(url, headers=headers)
            return resp.status_code < 400
        except httpx.RequestError:
            return False
