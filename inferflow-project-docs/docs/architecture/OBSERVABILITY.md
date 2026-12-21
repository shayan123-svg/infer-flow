# Observability

## 1. Goals

Operators must understand system health, routing decisions, provider performance, cost/usage, failures and resource consumption without exposing sensitive prompts or credentials.

## 2. Structured logs

Use JSON structured logs with:
- timestamp;
- severity;
- service/component;
- environment;
- request_id/trace_id;
- organization_id (safe internal identifier);
- event name;
- duration;
- normalized error code.

Never log authorization headers, API keys, encrypted/plaintext credentials, full prompts or full responses by default.

## 3. Metrics

Recommended metrics:
- `inferflow_http_requests_total`
- `inferflow_http_request_duration_seconds`
- `inferflow_inference_requests_total`
- `inferflow_provider_attempts_total`
- `inferflow_provider_latency_seconds`
- `inferflow_routing_duration_seconds`
- `inferflow_cache_requests_total`
- `inferflow_tokens_total` (label usage source)
- `inferflow_estimated_cost_total`
- `inferflow_worker_jobs_total`
- `inferflow_worker_queue_depth`
- process RSS and CPU metrics.

Avoid high-cardinality labels such as request IDs, user IDs, prompt text or arbitrary model input. Use IDs in logs/traces, not metric labels.

## 4. Tracing

Use OpenTelemetry-compatible spans:
- HTTP request;
- authentication;
- validation;
- cache lookup;
- routing;
- agent workflow (when used);
- provider attempt;
- persistence;
- response stream.

Propagate trace context through worker jobs.

## 5. Dashboard

Initial dashboards:
- API health and request rate.
- p50/p95/p99 latency.
- Provider success/failure and latency.
- Routing distribution.
- Cache hit/miss.
- Token usage and estimated cost.
- Worker backlog.
- CPU and memory.

## 6. Privacy

Telemetry is metadata-first. Any prompt/response capture must be explicit, permissioned, redacted where possible, time-limited and clearly visible to operators.
