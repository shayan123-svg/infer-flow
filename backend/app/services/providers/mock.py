"""Deterministic mock provider adapter for tests and local offline verification."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from app.services.providers.base import (
    NormalizedChatRequest,
    NormalizedChatResponse,
    NormalizedStreamChunk,
    NormalizedUsage,
)
from app.services.providers.errors import ProviderError


class MockProviderAdapter:
    """Deterministic in-process provider with configurable failures and latency."""

    provider_type = "mock"

    def __init__(
        self,
        *,
        response_text: str | None = None,
        delay_seconds: float = 0.0,
        error: ProviderError | None = None,
        fail_first_n: int = 0,
        stream_chunks: list[str] | None = None,
        report_usage: bool = True,
    ) -> None:
        self.response_text = response_text
        self.delay_seconds = delay_seconds
        self.error = error
        self.fail_first_n = fail_first_n
        self.stream_chunks = stream_chunks
        self.report_usage = report_usage
        self.call_count = 0

    def _compute_text(self, request: NormalizedChatRequest) -> str:
        if self.response_text is not None:
            return self.response_text
        last_user = next(
            (m.content for m in reversed(request.messages) if m.role == "user"),
            "",
        )
        return f"[mock:{request.model}] {last_user}".strip()

    async def chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> NormalizedChatResponse:
        self.call_count += 1
        if self.delay_seconds > 0:
            await asyncio.sleep(self.delay_seconds)
        if self.error is not None and (
            self.fail_first_n <= 0 or self.call_count <= self.fail_first_n
        ):
            raise self.error

        content = self._compute_text(request)
        if self.report_usage:
            in_tok = max(1, sum(len(m.content.split()) for m in request.messages))
            out_tok = max(1, len(content.split()))
            usage = NormalizedUsage(
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=in_tok + out_tok,
                source="provider_reported",
            )
        else:
            usage = NormalizedUsage(source="unknown")

        return NormalizedChatResponse(
            content=content,
            model=request.model,
            finish_reason="stop",
            provider_request_id=f"mock-req-{self.call_count}",
            usage=usage,
        )

    async def stream_chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> AsyncIterator[NormalizedStreamChunk]:
        self.call_count += 1
        if self.delay_seconds > 0:
            await asyncio.sleep(self.delay_seconds)
        if self.error is not None and (
            self.fail_first_n <= 0 or self.call_count <= self.fail_first_n
        ):
            raise self.error

        content = self._compute_text(request)
        pieces = self.stream_chunks or [f"{part} " for part in content.split()]
        if pieces:
            pieces = list(pieces)
            pieces[-1] = pieces[-1].rstrip()

        for piece in pieces:
            yield NormalizedStreamChunk(
                delta_content=piece,
                model=request.model,
                provider_request_id=f"mock-stream-{self.call_count}",
            )

        usage: NormalizedUsage | None = None
        if self.report_usage:
            in_tok = max(1, sum(len(m.content.split()) for m in request.messages))
            out_tok = max(1, len(content.split()))
            usage = NormalizedUsage(
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=in_tok + out_tok,
                source="provider_reported",
            )
        yield NormalizedStreamChunk(
            delta_content="",
            finish_reason="stop",
            model=request.model,
            provider_request_id=f"mock-stream-{self.call_count}",
            usage=usage,
        )

    async def health_check(self, *, timeout_seconds: float = 5.0) -> bool:
        _ = timeout_seconds
        return self.error is None
