"""Usage normalization, heuristic token estimation, and pricing snapshot cost calculation."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.database.models import ModelRecord
from app.services.providers.base import NormalizedChatMessage, NormalizedUsage

_MILLION = Decimal("1000000")


def estimate_text_tokens(text: str) -> int:
    """Coarse heuristic token estimate (~4 chars/token). Never labeled as provider_reported."""
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, (len(cleaned) + 3) // 4)


def estimate_messages_tokens(messages: list[NormalizedChatMessage]) -> int:
    """Estimate input tokens across normalized chat messages."""
    total = 0
    for msg in messages:
        total += 4  # approximate message framing overhead
        total += estimate_text_tokens(msg.content)
    return max(1, total) if messages else 0


def build_pricing_snapshot(model: ModelRecord) -> dict[str, Any]:
    """Capture a versioned pricing snapshot with source and timestamp metadata."""
    return {
        "model_id": str(model.id),
        "provider_model_name": model.provider_model_name,
        "input_price_per_1m": (
            str(model.input_price_per_1m) if model.input_price_per_1m is not None else None
        ),
        "output_price_per_1m": (
            str(model.output_price_per_1m) if model.output_price_per_1m is not None else None
        ),
        "currency": model.currency,
        "pricing_source": model.pricing_source,
        "pricing_verified": model.pricing_verified,
        "pricing_effective_at": (
            model.pricing_effective_at.isoformat()
            if model.pricing_effective_at is not None
            else None
        ),
        "captured_at": datetime.now(tz=UTC).isoformat(),
    }


def estimate_cost_usd(
    *,
    input_tokens: int | None,
    output_tokens: int | None,
    input_price_per_1m: Decimal | None,
    output_price_per_1m: Decimal | None,
) -> Decimal | None:
    """Compute estimated cost from token counts and configured prices; None if incomplete."""
    if input_price_per_1m is None or output_price_per_1m is None:
        return None
    if input_tokens is None or output_tokens is None:
        return None
    cost = (
        (Decimal(input_tokens) * input_price_per_1m)
        + (Decimal(output_tokens) * output_price_per_1m)
    ) / _MILLION
    return cost.quantize(Decimal("0.00000001"))


def finalize_usage(
    provider_usage: NormalizedUsage,
    *,
    messages: list[NormalizedChatMessage],
    output_text: str,
) -> NormalizedUsage:
    """Preserve provider-reported usage; otherwise emit clearly labeled 'estimated' usage."""
    if provider_usage.source == "provider_reported" and (
        provider_usage.input_tokens is not None or provider_usage.output_tokens is not None
    ):
        return provider_usage
    in_tok = estimate_messages_tokens(messages)
    out_tok = estimate_text_tokens(output_text)
    return NormalizedUsage(
        input_tokens=in_tok,
        output_tokens=out_tok,
        total_tokens=in_tok + out_tok,
        source="estimated",
    )
