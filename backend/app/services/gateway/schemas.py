"""Validated OpenAI-compatible chat completion request/response schemas."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["system", "user", "assistant", "tool"]
    content: str = Field(max_length=200_000)
    name: str | None = Field(default=None, max_length=128)
    tool_call_id: str | None = Field(default=None, max_length=128)
    tool_calls: list[dict[str, Any]] | None = None


class InferFlowRequestOptions(BaseModel):
    """Explicit InferFlow extension options; unknown keys are strictly rejected."""

    model_config = ConfigDict(extra="forbid")

    routing_policy: str | None = Field(default=None, min_length=1, max_length=128)
    task_type: str = Field(default="general", min_length=1, max_length=64)
    max_cost: float | None = Field(default=None, ge=0.0)
    max_latency_ms: float | None = Field(default=None, gt=0.0)
    allowed_providers: list[str] | None = None
    allowed_models: list[str] | None = None
    allowed_regions: list[str] | None = None
    require_local_only: bool = False
    prompt_version: str = Field(default="v1", min_length=1, max_length=64)
    cache_enabled: bool | None = None
    semantic_cache_enabled: bool = False
    sensitive: bool = False
    personalized: bool = False
    time_sensitive: bool = False
    use_agent: bool = False


class ChatCompletionRequest(BaseModel):
    """OpenAI-compatible /v1/chat/completions request payload."""

    model_config = ConfigDict(extra="forbid")

    model: str = Field(default="auto", min_length=1, max_length=200)
    messages: list[ChatMessage] = Field(min_length=1, max_length=256)
    stream: bool = False
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    top_p: float | None = Field(default=None, gt=0.0, le=1.0)
    max_tokens: int | None = Field(default=None, ge=1)
    seed: int | None = None
    stop: str | list[str] | None = None
    response_format: dict[str, Any] | None = None
    tools: list[dict[str, Any]] | None = None
    tool_choice: Any | None = None
    user: str | None = Field(default=None, max_length=128)
    inferflow: InferFlowRequestOptions = Field(default_factory=InferFlowRequestOptions)


class CompletionChoiceMessage(BaseModel):
    role: Literal["assistant"] = "assistant"
    content: str
    tool_calls: list[dict[str, Any]] | None = None


class CompletionChoice(BaseModel):
    index: int = 0
    message: CompletionChoiceMessage
    finish_reason: str | None = "stop"


class CompletionUsage(BaseModel):
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


class InferFlowResponseMeta(BaseModel):
    request_id: str
    selected_model_id: str
    selected_model_name: str
    provider_type: str
    cache_status: str
    routing_policy: str
    routing_policy_version: int
    attempt_count: int
    usage_source: str
    estimated_cost_usd: float | None = None
    gateway_latency_ms: float
    provider_latency_ms: float | None = None
    used_agent: bool = False
    semantic_similarity: float | None = None


class ChatCompletionResponse(BaseModel):
    id: str
    object: Literal["chat.completion"] = "chat.completion"
    created: int
    model: str
    choices: list[CompletionChoice]
    usage: CompletionUsage
    inferflow: InferFlowResponseMeta
