# Initial API Specification

This is the initial contract. Keep it versioned and update tests and documentation with every breaking change.

## 1. General conventions

- Base path: `/api/v1` for control-plane APIs.
- OpenAI-compatible inference path: `/v1/chat/completions`.
- JSON request/response unless streaming is requested.
- Authentication: `Authorization: Bearer <inferflow-api-key>`.
- Correlation: accept a validated `X-Request-ID` or generate one; return it in response headers.
- Errors use a normalized schema and do not expose secrets/provider stack traces.

## 2. Health

### GET `/health/live`
Returns process liveness.

### GET `/health/ready`
Checks required dependencies and returns readiness. Do not expose credentials or internal connection strings.

## 3. Inference

### POST `/v1/chat/completions`

Request example:

```json
{
  "model": "auto",
  "messages": [
    {"role": "user", "content": "Explain distributed systems briefly."}
  ],
  "stream": false,
  "temperature": 0.2,
  "max_tokens": 500,
  "inferflow": {
    "routing_policy": "balanced",
    "max_cost": 0.01,
    "max_latency_ms": 3000,
    "allowed_providers": ["ollama", "openrouter"]
  }
}
```

The example is illustrative. Validate supported fields and reject unknown routing options unless explicitly configured. Do not silently ignore safety-relevant parameters.

Response should follow a documented OpenAI-compatible shape where feasible, with additional InferFlow metadata either in a documented response field or headers:
- request ID;
- selected internal model ID;
- cache status;
- routing policy/version;
- provider attempt count;
- usage source.

Do not expose provider credentials or internal exception details.

### Streaming
Support SSE-compatible chunk streaming. Define behavior for:
- client disconnect;
- provider error after partial output;
- cancellation;
- final usage event;
- request persistence after completion.

Do not claim transparent failover after partial content has already been streamed unless protocol semantics make it safe. Usually a retry after partial output risks duplicated/inconsistent output.

## 4. Control-plane endpoints

Initial planned routes:
- `POST /api/v1/auth/...`
- `GET /api/v1/providers`
- `POST /api/v1/providers`
- `PATCH /api/v1/providers/{provider_id}`
- `DELETE /api/v1/providers/{provider_id}`
- `GET /api/v1/models`
- `POST /api/v1/models`
- `GET /api/v1/routing-policies`
- `POST /api/v1/routing-policies`
- `PATCH /api/v1/routing-policies/{policy_id}`
- `GET /api/v1/requests`
- `GET /api/v1/requests/{request_id}`
- `GET /api/v1/analytics/overview`
- `POST /api/v1/benchmarks`

Implement only routes required by the current roadmap phase.

## 5. Normalized error format

Example:

```json
{
  "error": {
    "code": "provider_timeout",
    "message": "The selected provider did not respond within the configured timeout.",
    "request_id": "uuid",
    "retryable": true
  }
}
```

Avoid returning raw provider response bodies if they may contain sensitive data.

## 6. Idempotency

Support `Idempotency-Key` for eligible non-streaming requests if implemented. Scope keys to tenant and endpoint. Define retention and conflict behavior. Do not assume every provider operation is safe to retry.

## 7. API contract tests

Validate schema compatibility, auth, tenant isolation, streaming, error mapping, timeouts, retry behavior and request IDs.
