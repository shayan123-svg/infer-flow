"""Prometheus metrics registry with strictly low-cardinality labels."""

from __future__ import annotations

from dataclasses import dataclass

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram


@dataclass
class MetricsRegistry:
    """Isolated Prometheus registry holding all InferFlow operational metrics."""

    registry: CollectorRegistry
    http_requests_total: Counter
    http_request_duration_seconds: Histogram
    inference_requests_total: Counter
    provider_attempts_total: Counter
    provider_latency_seconds: Histogram
    routing_duration_seconds: Histogram
    cache_requests_total: Counter
    tokens_total: Counter
    estimated_cost_total: Counter
    worker_jobs_total: Counter
    worker_queue_depth: Gauge


def create_metrics_registry() -> MetricsRegistry:
    """Create a fresh CollectorRegistry with standard InferFlow metrics."""
    registry = CollectorRegistry()
    return MetricsRegistry(
        registry=registry,
        http_requests_total=Counter(
            "inferflow_http_requests_total",
            "Total HTTP requests handled by the InferFlow API.",
            labelnames=("method", "route", "status_code"),
            registry=registry,
        ),
        http_request_duration_seconds=Histogram(
            "inferflow_http_request_duration_seconds",
            "HTTP request duration in seconds.",
            labelnames=("method", "route"),
            registry=registry,
        ),
        inference_requests_total=Counter(
            "inferflow_inference_requests_total",
            "Total inference gateway requests by status, strategy, and cache status.",
            labelnames=("status", "strategy", "cache_status"),
            registry=registry,
        ),
        provider_attempts_total=Counter(
            "inferflow_provider_attempts_total",
            "Total upstream provider execution attempts.",
            labelnames=("provider_type", "outcome", "error_code"),
            registry=registry,
        ),
        provider_latency_seconds=Histogram(
            "inferflow_provider_latency_seconds",
            "Upstream provider execution latency in seconds.",
            labelnames=("provider_type", "outcome"),
            registry=registry,
        ),
        routing_duration_seconds=Histogram(
            "inferflow_routing_duration_seconds",
            "Deterministic and assisted routing duration in seconds.",
            labelnames=("strategy", "used_agent"),
            registry=registry,
        ),
        cache_requests_total=Counter(
            "inferflow_cache_requests_total",
            "Cache lookup outcomes by cache type.",
            labelnames=("cache_type", "outcome"),
            registry=registry,
        ),
        tokens_total=Counter(
            "inferflow_tokens_total",
            "Token counts labeled by direction and usage source.",
            labelnames=("direction", "usage_source"),
            registry=registry,
        ),
        estimated_cost_total=Counter(
            "inferflow_estimated_cost_total",
            "Estimated inference cost in USD labeled by usage source.",
            labelnames=("usage_source",),
            registry=registry,
        ),
        worker_jobs_total=Counter(
            "inferflow_worker_jobs_total",
            "Total background worker jobs processed.",
            labelnames=("job_type", "outcome"),
            registry=registry,
        ),
        worker_queue_depth=Gauge(
            "inferflow_worker_queue_depth",
            "Current depth of the InferFlow worker queue.",
            labelnames=("queue",),
            registry=registry,
        ),
    )
