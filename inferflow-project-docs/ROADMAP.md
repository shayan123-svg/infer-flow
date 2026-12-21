# Implementation Roadmap

Follow the phases in order. Do not skip foundational correctness work to build advanced UI or agent features.

## Phase 0 — Reconnaissance and project foundation
Deliverables:
- Inspect repository and preserve existing work.
- Monorepo structure and project conventions.
- Architecture docs and ADR.
- Root README, Makefile and environment example.
- Initial CI workflow for formatting/lint/type checks.
Exit criteria:
- Clean repository structure.
- No committed secrets.
- Developer setup instructions verified.

## Phase 1 — Local infrastructure and service skeleton
Deliverables:
- Docker Compose for PostgreSQL + pgvector and Redis.
- FastAPI app with `/health/live` and `/health/ready`.
- Next.js app shell and backend connectivity indicator.
- SQLAlchemy/Alembic setup.
- Structured logging and correlation ID middleware.
Exit criteria:
- Local services start reliably.
- Readiness fails when required dependency is unavailable.
- Basic frontend/backend tests pass.

## Phase 2 — Identity, configuration and model registry
Deliverables:
- Dashboard authentication.
- Secure provider credential storage.
- Model/provider registry.
- Configuration validation.
- Initial audit events.
Exit criteria:
- Secrets are never returned by APIs.
- Provider credentials encrypted at rest.
- Model list is tenant-scoped.

## Phase 3 — Inference gateway and provider adapters
Deliverables:
- Versioned request/response schemas.
- Common provider adapter interface.
- First cloud-compatible provider adapter.
- Optional Ollama adapter.
- Non-streaming and streaming execution.
- Timeouts, cancellation, bounded retries and normalized errors.
Exit criteria:
- End-to-end inference request works.
- Provider failures are covered by tests.
- Request and attempt metadata are persisted.

## Phase 4 — Deterministic routing
Deliverables:
- Capability and constraint filter.
- Configurable policies.
- Cost/latency/reliability scoring.
- Explainable routing decision.
- Provider fallback.
Exit criteria:
- Hard constraints always win over score.
- No eligible model returns a clear error.
- Routing tests cover boundary cases and deterministic repeatability.

## Phase 5 — Usage, caching and observability
Deliverables:
- Provider-reported usage ingestion.
- Estimated cost calculations with price-source timestamp.
- Exact cache with canonical key and tenant namespace.
- Metrics and traces.
- Request history and analytics UI.
Exit criteria:
- Usage distinguishes estimated from provider-reported values.
- Cache isolation tests pass.
- No sensitive content is logged by default.

## Phase 6 — Rust performance core
Deliverables:
- Python baseline benchmarks.
- PyO3/maturin extension.
- One or more profiled hot-path functions.
- Cross-language correctness tests.
- Performance report.
Exit criteria:
- Same output semantics as Python reference.
- Benchmarks include boundary overhead and realistic inputs.
- Rust retained only where measured results justify it.

## Phase 7 — Agentic workflows and evaluation
Deliverables:
- LangGraph workflow for complex routing assistance.
- Typed state and strict tool schemas.
- Deterministic policy validator.
- Evaluation dataset and baseline comparisons.
- Agent traces and decision audit.
Exit criteria:
- Agent cannot bypass hard constraints.
- Agent failure falls back safely to deterministic routing.
- Evaluation compares agentic vs deterministic routing.

## Phase 8 — Semantic cache and benchmarking
Deliverables:
- pgvector-backed embedding index.
- Opt-in semantic cache policies.
- Eligibility filters and similarity thresholds.
- Benchmark job worker.
- Reproducible model comparison reports.
Exit criteria:
- Cross-tenant and sensitive-request cache protections pass.
- Semantic cache can be disabled per tenant/policy.
- Benchmark results record configuration and timestamp.

## Phase 9 — Production hardening and local release
Deliverables:
- RBAC and quotas.
- Backup/restore scripts.
- Container hardening and resource limits.
- Security and dependency scans.
- Load and soak tests.
- Production-like Compose profile.
- Operations runbook.
Exit criteria:
- Restore drill succeeds.
- Critical security tests pass.
- Release checklist completed.
- Known limitations documented.

## Change control
Any change to the architecture, API contract, security posture, or data retention must be documented in an ADR and reflected in tests/docs.
