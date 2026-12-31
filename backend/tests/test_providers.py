"""Contract and resilience tests for provider adapters, retries, and cooldown tracking."""

from __future__ import annotations

import json
import uuid

import httpx
import pytest

from app.core.config import Settings
from app.core.errors import InferFlowError
from app.services.providers.base import (
    NormalizedChatMessage,
    NormalizedChatRequest,
    ProviderConnectionConfig,
)
from app.services.providers.errors import ProviderError
from app.services.providers.gemini import GeminiAdapter
from app.services.providers.health import ModelHealthTracker
from app.services.providers.mock import MockProviderAdapter
from app.services.providers.ollama import OllamaAdapter
from app.services.providers.openai_compat import OpenAICompatibleAdapter
from app.services.providers.openrouter import OpenRouterAdapter
from app.services.providers.registry import build_provider_adapter
from app.services.providers.retry import run_with_retry_and_timeout


def _sample_request(model: str = "test-model") -> NormalizedChatRequest:
    return NormalizedChatRequest(
        model=model,
        messages=[NormalizedChatMessage(role="user", content="hello world")],
        request_id="req-prov-1",
    )


async def test_mock_provider_chat_and_streaming() -> None:
    adapter = MockProviderAdapter(response_text="alpha beta", report_usage=True)
    resp = await adapter.chat_completion(_sample_request())
    assert resp.content == "alpha beta"
    assert resp.usage.source == "provider_reported"
    assert resp.usage.total_tokens == 4

    chunks = [chunk async for chunk in adapter.stream_chat_completion(_sample_request())]
    assert "".join(c.delta_content for c in chunks) == "alpha beta"
    assert chunks[-1].finish_reason == "stop"
    assert chunks[-1].usage is not None


async def test_openai_compatible_adapter_contract_and_error_redaction() -> None:
    def _handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        assert req.headers["Authorization"] == "Bearer sk-upstream-secret"
        assert req.headers["X-Request-ID"] == "req-prov-1"
        if body.get("stream"):
            sse = (
                'data: {"id":"cmpl-1","model":"gpt-x","choices":[{"delta":{"content":"Hi "},'
                '"finish_reason":null}]}\n\n'
                'data: {"id":"cmpl-1","model":"gpt-x","choices":[{"delta":{"content":"there"},'
                '"finish_reason":"stop"}],"usage":{"prompt_tokens":5,"completion_tokens":2,'
                '"total_tokens":7}}\n\n'
                "data: [DONE]\n\n"
            )
            return httpx.Response(200, text=sse, headers={"content-type": "text/event-stream"})
        if body["model"] == "fail-401":
            return httpx.Response(401, text="leaked sk-upstream-secret details")
        if body["model"] == "fail-429":
            return httpx.Response(429, text="rate limited")
        if body["model"] == "bad-json":
            return httpx.Response(200, text="not-json")
        return httpx.Response(
            200,
            json={
                "id": "cmpl-42",
                "model": "gpt-x",
                "choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as http_client:
        adapter = OpenAICompatibleAdapter(
            base_url="https://provider.example/v1",
            api_key="sk-upstream-secret",
            http_client=http_client,
        )
        ok = await adapter.chat_completion(_sample_request("gpt-x"))
        assert ok.content == "ok"
        assert ok.usage.source == "provider_reported"
        assert ok.usage.total_tokens == 4

        chunks = [c async for c in adapter.stream_chat_completion(_sample_request("gpt-x"))]
        assert "".join(c.delta_content for c in chunks) == "Hi there"
        assert chunks[-1].usage is not None and chunks[-1].usage.total_tokens == 7

        with pytest.raises(ProviderError) as exc_401:
            await adapter.chat_completion(_sample_request("fail-401"))
        assert exc_401.value.code == "provider_auth_failed"
        assert exc_401.value.retryable is False
        assert "sk-upstream-secret" not in str(exc_401.value)

        with pytest.raises(ProviderError) as exc_429:
            await adapter.chat_completion(_sample_request("fail-429"))
        assert exc_429.value.code == "provider_rate_limited"
        assert exc_429.value.retryable is True

        with pytest.raises(ProviderError) as exc_bad:
            await adapter.chat_completion(_sample_request("bad-json"))
        assert exc_bad.value.code == "provider_malformed_response"


async def test_openrouter_adapter_headers() -> None:
    def _handler(req: httpx.Request) -> httpx.Response:
        assert req.headers["HTTP-Referer"] == "https://inferflow.local"
        assert req.headers["X-Title"] == "InferFlow"
        return httpx.Response(
            200,
            json={
                "id": "or-1",
                "model": "openai/gpt-4o-mini",
                "choices": [{"message": {"content": "routed"}, "finish_reason": "stop"}],
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as http_client:
        adapter = OpenRouterAdapter(
            api_key="or-secret",
            http_referer="https://inferflow.local",
            http_client=http_client,
        )
        resp = await adapter.chat_completion(_sample_request("openai/gpt-4o-mini"))
        assert resp.content == "routed"
        assert resp.usage.source == "unknown"


async def test_gemini_adapter_uses_header_auth_not_query_key() -> None:
    def _handler(req: httpx.Request) -> httpx.Response:
        assert "key=" not in str(req.url)
        assert req.headers["x-goog-api-key"] == "gem-secret"
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {"parts": [{"text": "gemini-ok"}]},
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 4,
                    "candidatesTokenCount": 2,
                    "totalTokenCount": 6,
                },
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as http_client:
        adapter = GeminiAdapter(api_key="gem-secret", http_client=http_client)
        resp = await adapter.chat_completion(_sample_request("gemini-2.5-flash"))
        assert resp.content == "gemini-ok"
        assert resp.usage.source == "provider_reported"
        assert resp.usage.total_tokens == 6


async def test_ollama_adapter_chat_and_ndjson_stream() -> None:
    def _handler(req: httpx.Request) -> httpx.Response:
        body = json.loads(req.content.decode("utf-8"))
        if body.get("stream"):
            ndjson = (
                '{"model":"llama3","message":{"content":"loc"},"done":false}\n'
                '{"model":"llama3","message":{"content":"al"},"done":true,'
                '"prompt_eval_count":3,"eval_count":2}\n'
            )
            return httpx.Response(200, text=ndjson)
        return httpx.Response(
            200,
            json={
                "model": "llama3",
                "message": {"content": "hello-local"},
                "done": True,
                "prompt_eval_count": 3,
                "eval_count": 2,
            },
        )

    async with httpx.AsyncClient(transport=httpx.MockTransport(_handler)) as http_client:
        adapter = OllamaAdapter(http_client=http_client)
        resp = await adapter.chat_completion(_sample_request("llama3"))
        assert resp.content == "hello-local"
        assert resp.usage.total_tokens == 5

        chunks = [c async for c in adapter.stream_chat_completion(_sample_request("llama3"))]
        assert "".join(c.delta_content for c in chunks) == "local"
        assert chunks[-1].usage is not None and chunks[-1].usage.total_tokens == 5


async def test_retry_and_cooldown_behavior() -> None:
    mock_retry = MockProviderAdapter(
        error=ProviderError(code="provider_unavailable", message="temp", retryable=True),
        fail_first_n=1,
    )
    resp, attempts = await run_with_retry_and_timeout(
        lambda: mock_retry.chat_completion(_sample_request()),
        timeout_seconds=1.0,
        max_retries=2,
        base_delay_seconds=0.0,
    )
    assert attempts == 2
    assert resp.content.startswith("[mock:")

    mock_non_retry = MockProviderAdapter(
        error=ProviderError(code="provider_bad_request", message="bad", retryable=False)
    )
    with pytest.raises(ProviderError):
        await run_with_retry_and_timeout(
            lambda: mock_non_retry.chat_completion(_sample_request()),
            timeout_seconds=1.0,
            max_retries=3,
            base_delay_seconds=0.0,
        )
    assert mock_non_retry.call_count == 1

    tracker = ModelHealthTracker(failure_threshold=2, cooldown_seconds=30.0)
    mid = uuid.uuid4()
    tracker.record_success(mid, 120.0)
    tracker.record_failure(mid, error_code="provider_timeout", retryable=True)
    assert tracker.get_observation(mid).in_cooldown is False
    tracker.record_failure(mid, error_code="provider_timeout", retryable=True)
    assert tracker.get_observation(mid).in_cooldown is True
    tracker.record_success(mid, 80.0)
    assert tracker.get_observation(mid).in_cooldown is False


def test_registry_enforces_mock_flag_and_ssrf(test_settings: Settings) -> None:
    with pytest.raises(InferFlowError) as exc_mock:
        build_provider_adapter(
            ProviderConnectionConfig(provider_type="mock", base_url=None, credentials={}),
            settings=test_settings,
        )
    assert exc_mock.value.code == "mock_provider_disabled"

    with pytest.raises(InferFlowError) as exc_ssrf:
        build_provider_adapter(
            ProviderConnectionConfig(
                provider_type="openai_compatible",
                base_url="http://169.254.169.254/latest",
                credentials={},
            ),
            settings=test_settings,
        )
    assert exc_ssrf.value.code == "unsafe_provider_url"
