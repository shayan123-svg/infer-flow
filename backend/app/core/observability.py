"""OpenTelemetry tracing setup without mandatory external collectors."""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import SpanProcessor, TracerProvider
from opentelemetry.trace import NoOpTracer, Tracer


def configure_tracer(
    *,
    service_name: str,
    enabled: bool = True,
    span_processor: SpanProcessor | None = None,
) -> Tracer:
    """Create a scoped OpenTelemetry Tracer (in-process SDK or NoOp when disabled)."""
    if not enabled:
        return NoOpTracer()
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    if span_processor is not None:
        provider.add_span_processor(span_processor)
    return provider.get_tracer(service_name)


def get_noop_tracer() -> Tracer:
    """Return a safe no-op tracer."""
    return trace.NoOpTracer()
