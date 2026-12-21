# System Architecture

## 1. Architectural style

Use a modular monolith for the API/control plane and a separately runnable worker process for asynchronous work. Deploy local dependencies with Docker Compose. Keep domain modules separated in code; do not create network services until scaling evidence justifies it.

## 2. Logical planes

### Control plane
Responsible for users, organizations, provider credentials, model registry, routing policies, quotas, configuration and audit history.

### Inference data plane
Responsible for authentication of client API keys, request validation, cache lookup, model selection, provider execution, streaming, fallback, usage capture and request telemetry.

The two planes may initially share one FastAPI deployment and codebase, but should have separate routers, authorization dependencies and domain services. Avoid making inference depend on dashboard browser sessions.

## 3. Component boundaries

- `api`: HTTP routes, dependencies and versioning.
- `auth`: dashboard sessions, API keys, roles and authorization.
- `gateway`: client request lifecycle and response normalization.
- `routing`: hard constraint filtering, scoring and policy explanation.
- `providers`: provider adapters and capability normalization.
- `inference`: execution, retries, timeout and streaming coordination.
- `agents`: bounded LangGraph workflows; optional and never authoritative.
- `cache`: exact cache and later semantic cache.
- `usage`: tokens, pricing snapshots and cost accounting.
- `analytics`: query models and reporting.
- `benchmarks`: controlled test runs and results.
- `database`: SQLAlchemy models, repositories and migrations.
- `workers`: background tasks for benchmarks, cleanup and aggregation.
- `rust_engine`: Python wrapper around native Rust extension.

## 4. Request lifecycle

1. Receive request and assign/validate request ID.
2. Authenticate client API key.
3. Enforce tenant scope, request size and rate limits.
4. Validate schema and supported parameters.
5. Determine cache eligibility.
6. Check exact cache if enabled.
7. Load active routing policy and eligible model metadata.
8. Apply hard constraints.
9. Rank eligible candidates using policy score.
10. Optionally invoke bounded agent workflow for configured complex cases.
11. Validate agent recommendation against hard constraints and policy.
12. Execute provider request with timeout/cancellation.
13. On retryable failure, retry within bounded policy or fail over.
14. Normalize response and usage.
15. Persist request/attempt/usage metadata.
16. Update model health/performance observations.
17. Return response or stream chunks to client.

For streaming, persist final outcome and usage after stream completion. Handle client disconnects and provider cancellation.

## 5. Routing decision invariants

- A model failing a hard constraint cannot be selected.
- A disabled/unhealthy model cannot be selected unless explicit policy permits a controlled probe.
- Agent output is untrusted and schema-validated.
- Every decision records policy version, candidate set, rejected candidates/reasons, selected model and score inputs.
- A routing decision must be reproducible from recorded policy and model observations where possible.

## 6. Provider adapter interface

Define a provider-neutral interface for:
- capability discovery/registration;
- chat completion;
- streaming chat completion;
- usage normalization;
- provider error classification;
- health/availability state.

Provider-specific request fields must remain isolated in adapter code. Do not leak provider-specific SDK objects into domain services.

## 7. Resilience

- Explicit connect/read/overall timeouts.
- Bounded exponential backoff with jitter for retryable failures.
- Do not retry non-idempotent operations blindly.
- Circuit breaker or temporary provider cooldown after repeated failures.
- Concurrency limits per provider/model.
- Per-tenant quotas.
- Graceful handling of Redis loss: bypass cache if safe, but do not silently bypass security controls.
- Database outage should fail readiness and return normalized service errors.

## 8. Local topology

- Next.js frontend.
- FastAPI API.
- Worker process using same backend package.
- PostgreSQL + pgvector.
- Redis.
- Optional Ollama.
- Optional Prometheus/Grafana profile.
- Rust extension imported by Python.

Only frontend/API ports should be exposed on host by default. Bind database/cache/monitoring to localhost or internal Compose networks. Never expose provider credentials to frontend.

## 9. Scaling path

1. Profile and optimize modular monolith.
2. Scale API instances horizontally when stateless and session strategy supports it.
3. Scale workers independently.
4. Add queue durability/visibility and dead-letter handling if workload warrants it.
5. Extract provider execution or analytics services only when independent scaling, failure isolation or team ownership requires it.
6. Consider managed cloud infrastructure only as an optional deployment profile.

## 10. Technology baseline

- Python 3.12+
- FastAPI and Pydantic
- SQLAlchemy 2 async and Alembic
- PostgreSQL + pgvector
- Redis
- Next.js App Router + TypeScript
- LangGraph for optional bounded workflows
- Rust stable + PyO3 + maturin
- Docker Compose
- OpenTelemetry and Prometheus-compatible metrics
