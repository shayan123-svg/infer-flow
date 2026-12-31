"""Typed Python wrapper over the optional PyO3 native extension `inferflow_rust_engine`.

When the native wheel is not built or installed, every function falls back cleanly
to the exact pure-Python reference semantics.
"""

from __future__ import annotations

import hashlib
import json
import math
import unicodedata
from collections import deque
from typing import Any, Literal

try:
    import inferflow_rust_engine as _native

    RUST_ENGINE_AVAILABLE = True
except ImportError:  # pragma: no cover - exercised only when wheel is absent
    _native = None
    RUST_ENGINE_AVAILABLE = False

ENGINE_BACKEND: Literal["rust", "python"] = "rust" if RUST_ENGINE_AVAILABLE else "python"

_MAX_INPUT_BYTES = 10 * 1024 * 1024
_MAX_JSON_DEPTH = 64
_MAX_EMBEDDING_DIM = 4096
_MAX_DEDUP_CAPACITY = 1_000_000
_MAX_KEY_BYTES = 512
_MAX_WINDOW_SIZE = 100_000


def _py_normalize_text(text: str) -> str:
    if len(text.encode("utf-8")) > _MAX_INPUT_BYTES:
        raise ValueError(f"input length exceeds maximum allowed {_MAX_INPUT_BYTES} bytes")
    return unicodedata.normalize("NFC", text)


def _py_canonicalize_value(value: Any, depth: int = 0) -> Any:
    if depth > _MAX_JSON_DEPTH:
        raise ValueError(f"JSON nesting depth exceeds maximum allowed {_MAX_JSON_DEPTH}")
    if isinstance(value, str):
        return unicodedata.normalize("NFC", value)
    if isinstance(value, list):
        return [_py_canonicalize_value(item, depth + 1) for item in value]
    if isinstance(value, dict):
        return {
            str(k): _py_canonicalize_value(value[k], depth + 1)
            for k in sorted(value.keys(), key=str)
        }
    return value


def _py_canonicalize_json(json_str: str) -> str:
    if len(json_str.encode("utf-8")) > _MAX_INPUT_BYTES:
        raise ValueError(f"JSON payload size exceeds maximum allowed {_MAX_INPUT_BYTES} bytes")
    parsed = json.loads(json_str)
    canonical = _py_canonicalize_value(parsed, 0)
    return json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _py_sha256_canonical_json(json_str: str) -> str:
    canonical = _py_canonicalize_json(json_str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _py_build_redis_cache_key(
    organization_id: str,
    namespace_version: str,
    fingerprint: str,
) -> str:
    if not organization_id or not namespace_version or not fingerprint:
        raise ValueError("organization_id, namespace_version, and fingerprint must be non-empty")
    if ":" in organization_id or ":" in namespace_version:
        raise ValueError("organization_id and namespace_version must not contain ':'")
    return f"cache:exact:{organization_id}:{namespace_version}:{fingerprint}"


def _py_compute_local_embedding(text: str, dim: int = 64) -> list[float]:
    if len(text.encode("utf-8")) > _MAX_INPUT_BYTES:
        raise ValueError(f"input length exceeds maximum allowed {_MAX_INPUT_BYTES} bytes")
    if dim <= 0 or dim > _MAX_EMBEDDING_DIM:
        raise ValueError(f"embedding dim must be in 1..={_MAX_EMBEDDING_DIM}, got {dim}")
    cleaned = " ".join(text.lower().split())
    vector = [0.0] * dim
    if not cleaned:
        return vector
    padded = f" {cleaned} "
    grams: list[str] = [padded[i : i + 3] for i in range(max(1, len(padded) - 2))]
    grams.extend(cleaned.split())
    for gram in grams:
        digest = hashlib.blake2b(gram.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        idx = val % dim
        sign = 1.0 if ((val >> 1) & 1) == 0 else -1.0
        vector[idx] += sign
    norm = math.sqrt(sum(v * v for v in vector))
    if norm <= 1e-12:
        return vector
    return [round(v / norm, 8) for v in vector]


class _PyBoundedEventDedup:
    def __init__(self, capacity: int) -> None:
        if capacity <= 0 or capacity > _MAX_DEDUP_CAPACITY:
            raise ValueError(f"capacity must be in 1..={_MAX_DEDUP_CAPACITY}, got {capacity}")
        self._capacity = capacity
        self._order: deque[str] = deque()
        self._seen: set[str] = set()

    def check_and_insert(self, key: str) -> bool:
        encoded_len = len(key.encode("utf-8"))
        if encoded_len == 0 or encoded_len > _MAX_KEY_BYTES:
            raise ValueError(f"event key length must be in 1..={_MAX_KEY_BYTES} bytes")
        if key in self._seen:
            return False
        if len(self._order) == self._capacity:
            evicted = self._order.popleft()
            self._seen.discard(evicted)
        self._order.append(key)
        self._seen.add(key)
        return True

    def contains(self, key: str) -> bool:
        return key in self._seen

    def __len__(self) -> int:
        return len(self._seen)

    def clear(self) -> None:
        self._order.clear()
        self._seen.clear()


class _PyLatencyAggregator:
    def __init__(self, capacity: int = 100) -> None:
        if capacity <= 0 or capacity > _MAX_WINDOW_SIZE:
            raise ValueError(f"window capacity must be in 1..={_MAX_WINDOW_SIZE}, got {capacity}")
        self._samples: deque[float] = deque(maxlen=capacity)

    def record(self, latency_ms: float) -> None:
        if not math.isfinite(latency_ms) or latency_ms < 0.0:
            raise ValueError("latency_ms must be a finite non-negative number")
        self._samples.append(latency_ms)

    def record_batch(self, values: list[float]) -> None:
        for val in values:
            self.record(val)

    def summary(self) -> tuple[int, float | None, float | None, float | None, float | None]:
        if not self._samples:
            return (0, None, None, None, None)
        ordered = sorted(self._samples)
        n = len(ordered)
        mean = round(sum(ordered) / n, 3)

        def _pct(p: float) -> float:
            idx = max(0, min(n - 1, math.ceil((p / 100.0) * n) - 1))
            return round(ordered[idx], 3)

        return (n, mean, _pct(50.0), _pct(95.0), _pct(99.0))

    def __len__(self) -> int:
        return len(self._samples)

    def clear(self) -> None:
        self._samples.clear()


def normalize_text(text: str) -> str:
    if _native is not None:
        return str(_native.normalize_text(text))
    return _py_normalize_text(text)


def canonicalize_json(json_str: str) -> str:
    if _native is not None:
        return str(_native.canonicalize_json(json_str))
    return _py_canonicalize_json(json_str)


def sha256_canonical_json(json_str: str) -> str:
    if _native is not None:
        return str(_native.sha256_canonical_json(json_str))
    return _py_sha256_canonical_json(json_str)


def build_redis_cache_key(
    organization_id: str,
    namespace_version: str,
    fingerprint: str,
) -> str:
    if _native is not None:
        return str(_native.build_redis_cache_key(organization_id, namespace_version, fingerprint))
    return _py_build_redis_cache_key(organization_id, namespace_version, fingerprint)


def compute_local_embedding(text: str, dim: int = 64) -> list[float]:
    if _native is not None:
        return [float(v) for v in _native.compute_local_embedding(text, dim)]
    return _py_compute_local_embedding(text, dim)


class BoundedEventDedup:
    """Bounded FIFO event deduplicator delegating to Rust when installed."""

    def __init__(self, capacity: int) -> None:
        self._impl: Any = (
            _native.BoundedEventDedup(capacity)
            if _native is not None
            else _PyBoundedEventDedup(capacity)
        )

    def check_and_insert(self, key: str) -> bool:
        return bool(self._impl.check_and_insert(key))

    def contains(self, key: str) -> bool:
        return bool(self._impl.contains(key))

    def __len__(self) -> int:
        return int(self._impl.__len__())

    def clear(self) -> None:
        self._impl.clear()


class LatencyAggregator:
    """Bounded sliding-window latency aggregator delegating to Rust when installed."""

    def __init__(self, capacity: int = 100) -> None:
        self._impl: Any = (
            _native.LatencyAggregator(capacity)
            if _native is not None
            else _PyLatencyAggregator(capacity)
        )

    def record(self, latency_ms: float) -> None:
        self._impl.record(latency_ms)

    def record_batch(self, values: list[float]) -> None:
        self._impl.record_batch(values)

    def summary(self) -> tuple[int, float | None, float | None, float | None, float | None]:
        result = self._impl.summary()
        return (int(result[0]), result[1], result[2], result[3], result[4])

    def __len__(self) -> int:
        return int(self._impl.__len__())

    def clear(self) -> None:
        self._impl.clear()


__all__ = [
    "BoundedEventDedup",
    "ENGINE_BACKEND",
    "LatencyAggregator",
    "RUST_ENGINE_AVAILABLE",
    "build_redis_cache_key",
    "canonicalize_json",
    "compute_local_embedding",
    "normalize_text",
    "sha256_canonical_json",
]
