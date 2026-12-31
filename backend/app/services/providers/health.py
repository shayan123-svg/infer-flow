"""Rolling model health observations and temporary cooldown circuit breaker."""

from __future__ import annotations

import math
import time
import uuid
from collections import deque
from dataclasses import dataclass, field

from app.services.routing.types import ModelObservation


@dataclass
class _ModelStats:
    outcomes: deque[bool] = field(default_factory=lambda: deque(maxlen=100))
    latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=100))
    consecutive_failures: int = 0
    cooldown_until: float = 0.0
    cooldown_reason: str | None = None


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    sorted_vals = sorted(values)
    idx = max(0, min(len(sorted_vals) - 1, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 3)


class ModelHealthTracker:
    """In-memory rolling observation store and cooldown breaker keyed by model_id."""

    def __init__(
        self,
        *,
        failure_threshold: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self._stats: dict[uuid.UUID, _ModelStats] = {}

    def record_success(self, model_id: uuid.UUID, latency_ms: float) -> None:
        stats = self._stats.setdefault(model_id, _ModelStats())
        stats.outcomes.append(True)
        stats.latencies_ms.append(max(0.0, latency_ms))
        stats.consecutive_failures = 0
        stats.cooldown_until = 0.0
        stats.cooldown_reason = None

    def record_failure(self, model_id: uuid.UUID, *, error_code: str, retryable: bool) -> None:
        stats = self._stats.setdefault(model_id, _ModelStats())
        stats.outcomes.append(False)
        if retryable or error_code in {"provider_auth_failed", "provider_unavailable"}:
            stats.consecutive_failures += 1
            if stats.consecutive_failures >= self.failure_threshold:
                stats.cooldown_until = time.monotonic() + self.cooldown_seconds
                stats.cooldown_reason = error_code

    def get_observation(self, model_id: uuid.UUID) -> ModelObservation:
        stats = self._stats.get(model_id)
        if stats is None:
            return ModelObservation()
        now = time.monotonic()
        in_cooldown = stats.cooldown_until > now
        sample_count = len(stats.outcomes)
        success_rate = (
            round(sum(1 for ok in stats.outcomes if ok) / sample_count, 4)
            if sample_count > 0
            else None
        )
        lat_list = list(stats.latencies_ms)
        return ModelObservation(
            sample_count=sample_count,
            success_rate=success_rate,
            latency_p50_ms=_percentile(lat_list, 50),
            latency_p95_ms=_percentile(lat_list, 95),
            in_cooldown=in_cooldown,
            cooldown_reason=stats.cooldown_reason if in_cooldown else None,
        )

    def reset(self, model_id: uuid.UUID | None = None) -> None:
        if model_id is None:
            self._stats.clear()
        else:
            self._stats.pop(model_id, None)
