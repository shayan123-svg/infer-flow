"""Benchmark pure-Python reference vs PyO3 Rust native extension with full boundary overhead."""

from __future__ import annotations

import json
import math
import platform
import resource
import sys
import time
from collections.abc import Callable
from typing import Any

from app import rust_engine
from app.rust_engine import (
    _py_compute_local_embedding,
    _py_normalize_text,
    _py_sha256_canonical_json,
    _PyBoundedEventDedup,
    _PyLatencyAggregator,
)


def _measure(fn: Callable[[], Any], *, warmup: int, iterations: int) -> dict[str, float]:
    for _ in range(warmup):
        fn()
    samples_us: list[float] = []
    start_total = time.perf_counter()
    for _ in range(iterations):
        t0 = time.perf_counter_ns()
        fn()
        samples_us.append((time.perf_counter_ns() - t0) / 1000.0)
    total_s = time.perf_counter() - start_total
    ordered = sorted(samples_us)
    p50 = ordered[max(0, math.ceil(0.50 * len(ordered)) - 1)]
    p95 = ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]
    mean = sum(samples_us) / len(samples_us)
    return {
        "mean_us": round(mean, 3),
        "p50_us": round(p50, 3),
        "p95_us": round(p95, 3),
        "ops_per_sec": round(iterations / total_s, 1) if total_s > 0 else 0.0,
    }


def main() -> None:
    if not rust_engine.RUST_ENGINE_AVAILABLE:
        raise SystemExit("inferflow_rust_engine is not installed. Run `make rust-build` first.")

    small_text = "Explain distributed consensus caf\u0065\u0301 in one sentence."
    large_text = (
        "Distributed consensus protocols like Raft and Paxos coordinate state "
        "replication across nodes with Unicode caf\u0065\u0301 日本語. "
    ) * 120

    payload_small = json.dumps(
        {
            "organization_id": "11111111-1111-1111-1111-111111111111",
            "model_id": "model-1",
            "messages": [{"role": "user", "content": small_text}],
            "temperature": 0.0,
            "tools": [{"name": "search", "params": {"z": 1, "a": 2}}],
        },
        ensure_ascii=False,
    )
    payload_large = json.dumps(
        {
            "organization_id": "11111111-1111-1111-1111-111111111111",
            "model_id": "model-1",
            "messages": [{"role": "user", "content": large_text} for _ in range(4)],
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
        },
        ensure_ascii=False,
    )

    events = [f"evt-{i % 5000}" for i in range(10_000)]
    latencies = [float((i * 37) % 1500) + 0.25 for i in range(10_000)]

    benchmarks: list[tuple[str, int, int, Callable[[], Any], Callable[[], Any]]] = [
        (
            "normalize_text_small",
            500,
            5000,
            lambda: _py_normalize_text(small_text),
            lambda: rust_engine.normalize_text(small_text),
        ),
        (
            "normalize_text_large_12kb",
            50,
            500,
            lambda: _py_normalize_text(large_text),
            lambda: rust_engine.normalize_text(large_text),
        ),
        (
            "sha256_canonical_json_small",
            200,
            2000,
            lambda: _py_sha256_canonical_json(payload_small),
            lambda: rust_engine.sha256_canonical_json(payload_small),
        ),
        (
            "sha256_canonical_json_large_48kb",
            20,
            200,
            lambda: _py_sha256_canonical_json(payload_large),
            lambda: rust_engine.sha256_canonical_json(payload_large),
        ),
        (
            "embedding_64d_small",
            200,
            2000,
            lambda: _py_compute_local_embedding(small_text, 64),
            lambda: rust_engine.compute_local_embedding(small_text, 64),
        ),
        (
            "embedding_64d_large_12kb",
            10,
            100,
            lambda: _py_compute_local_embedding(large_text, 64),
            lambda: rust_engine.compute_local_embedding(large_text, 64),
        ),
        (
            "dedup_10k_events_cap_2048",
            5,
            25,
            lambda: _run_dedup_py(events),
            lambda: _run_dedup_rs(events),
        ),
        (
            "latency_aggregator_10k_batch_summary",
            5,
            50,
            lambda: _run_agg_py(latencies),
            lambda: _run_agg_rs(latencies),
        ),
    ]

    results: list[dict[str, Any]] = []
    for name, warmup, iters, py_fn, rs_fn in benchmarks:
        py_stats = _measure(py_fn, warmup=warmup, iterations=iters)
        rs_stats = _measure(rs_fn, warmup=warmup, iterations=iters)
        speedup = round(py_stats["mean_us"] / rs_stats["mean_us"], 2)
        results.append(
            {
                "name": name,
                "warmup": warmup,
                "iterations": iters,
                "python": py_stats,
                "rust": rs_stats,
                "speedup_x": speedup,
            }
        )

    rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    output = {
        "python": sys.version,
        "platform": platform.platform(),
        "peak_rss_mb": round(rss_kb / 1024.0, 2),
        "results": results,
    }
    print(json.dumps(output, indent=2))


def _run_dedup_py(events: list[str]) -> int:
    dedup = _PyBoundedEventDedup(2048)
    new_count = 0
    for evt in events:
        if dedup.check_and_insert(evt):
            new_count += 1
    return new_count


def _run_dedup_rs(events: list[str]) -> int:
    dedup = rust_engine.BoundedEventDedup(2048)
    new_count = 0
    for evt in events:
        if dedup.check_and_insert(evt):
            new_count += 1
    return new_count


def _run_agg_py(values: list[float]) -> tuple[Any, ...]:
    agg = _PyLatencyAggregator(10_000)
    agg.record_batch(values)
    return agg.summary()


def _run_agg_rs(values: list[float]) -> tuple[Any, ...]:
    agg = rust_engine.LatencyAggregator(10_000)
    agg.record_batch(values)
    return agg.summary()


if __name__ == "__main__":
    main()
