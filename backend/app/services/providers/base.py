"""Provider-neutral interfaces and normalized chat completion contracts."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

UsageSource = Literal["provider_reported", "estimated", "unknown"]


@dataclass(frozen=True)
class NormalizedChatMessage:
    role: str
    content: str
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[dict[str, Any]] | None = None


@dataclass(frozen=True)
class NormalizedUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    source: UsageSource = "unknown"


@dataclass(frozen=True)
class NormalizedChatRequest:
    model: str
    messages: list[NormalizedChatMessage]
    temperature: float | None = None
    top_p: float | None = None
    max_tokens: int | None = None
    seed: int | None = None
    stop: list[str] | None = None
    response_format: dict[str, Any] | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: Any | None = None
    stream: bool = False
    request_id: str = ""
    timeout_seconds: float = 30.0
    connect_timeout_seconds: float = 5.0


@dataclass(frozen=True)
class NormalizedChatResponse:
    content: str
    model: str
    finish_reason: str | None = "stop"
    provider_request_id: str | None = None
    usage: NormalizedUsage = field(default_factory=NormalizedUsage)
    tool_calls: list[dict[str, Any]] | None = None


@dataclass(frozen=True)
class NormalizedStreamChunk:
    delta_content: str = ""
    finish_reason: str | None = None
    provider_request_id: str | None = None
    usage: NormalizedUsage | None = None
    model: str | None = None


@dataclass(frozen=True)
class ProviderConnectionConfig:
    provider_type: str
    base_url: str | None
    credentials: dict[str, Any]
    extra_config: dict[str, Any] = field(default_factory=dict)


class ProviderAdapter(Protocol):
    """Typed contract implemented by every InferFlow provider adapter."""

    provider_type: str

    async def chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> NormalizedChatResponse: ...

    def stream_chat_completion(
        self,
        request: NormalizedChatRequest,
    ) -> AsyncIterator[NormalizedStreamChunk]: ...

    async def health_check(self, *, timeout_seconds: float = 5.0) -> bool: ...
