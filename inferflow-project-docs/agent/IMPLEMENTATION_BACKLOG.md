# Agent Implementation Backlog

Execute in order. Do not implement all items in one generation.

## Task 0.1 — Workspace reconnaissance
- Inspect files, Git status, runtime versions and existing project state.
- Do not delete or overwrite.
- Report findings and proposed setup.

Acceptance:
- Existing work identified.
- Missing prerequisites listed.
- No files modified before inspection report if repository is non-empty.

## Task 0.2 — Documentation and repo skeleton
- Create agreed directory structure.
- Preserve this documentation.
- Add `.gitignore`, `.env.example`, root README and Makefile skeleton.
- Add ADR-001.

Acceptance:
- No secret values in examples.
- Directory structure matches architecture docs.

## Task 1.1 — Compose database and cache
- PostgreSQL image with pgvector extension available.
- Redis.
- Named volumes, health checks, localhost-only ports, configurable credentials.

Acceptance:
- Services start and become healthy.
- Data survives restart.
- Ports are not bound publicly.

## Task 1.2 — Backend skeleton
- FastAPI app factory.
- Pydantic settings.
- Structured logging.
- Correlation/request ID middleware.
- Liveness and readiness endpoints.

Acceptance:
- Unit tests pass.
- Readiness accurately reflects dependency availability.
- Errors do not leak secrets.

## Task 1.3 — Frontend skeleton
- Next.js App Router, TypeScript.
- Accessible dashboard shell and navigation.
- Backend health status component.
- Loading, unavailable and error states.

Acceptance:
- Typecheck/lint pass.
- Health status comes from real backend endpoint, not hardcoded data.

## Task 1.4 — CI baseline
- Python format/lint/type/test.
- Frontend lint/type/test.
- Rust CI can be added when Rust crate exists.
- No secrets required in CI.

Acceptance:
- CI passes on a clean checkout.

## Phase 2 — Persistence and identity
- SQLAlchemy async engine/session.
- Alembic.
- Initial user/organization/membership/provider/model tables.
- Authentication and authorization.
- Secure API key lifecycle.
- Provider secret encryption service.
- Audit event service.

## Phase 3 — Provider abstraction
- Typed provider interface.
- Mock provider for tests.
- First OpenAI-compatible adapter.
- Ollama adapter optional.
- Gemini/OpenRouter adapters isolated and documented.
- Normalized errors and usage.
- Streaming contract tests.

## Phase 4 — Gateway
- OpenAI-compatible chat completion endpoint.
- Request validation and limits.
- Authentication and tenant scope.
- Provider execution and cancellation.
- Request/attempt persistence.
- Usage and latency records.

## Phase 5 — Deterministic routing
- Model capabilities.
- Hard filters.
- Scoring and strategy policies.
- Explainability and policy version.
- Health/cooldown and fallback.
- Unit/property tests.

## Phase 6 — Exact caching and observability
- Canonical request fingerprint.
- Tenant-safe Redis cache.
- Eligibility checks.
- OpenTelemetry traces.
- Prometheus metrics.
- Request history and analytics.

## Phase 7 — Rust extension
- Establish Python baselines.
- Implement one profiled operation.
- PyO3/maturin packaging.
- Python/Rust correctness and benchmark tests.
- Publish report.

## Phase 8 — Agentic workflows
- Add LangGraph.
- Typed state and bounded graph.
- Candidate recommendation.
- Deterministic policy validator.
- Timeouts and fallback.
- Evaluation dataset and comparison.

## Phase 9 — Semantic cache and benchmark jobs
- pgvector embedding index.
- Opt-in semantic cache.
- Conservative eligibility.
- Background benchmark worker.
- Reproducible reports.

## Phase 10 — Hardening
- RBAC and quotas.
- Backup/restore.
- Security scanning.
- Load/soak tests.
- Container hardening.
- Production-like local Compose.
- Documentation and release.

## Rules
- Every task must have tests and an explicit acceptance report.
- Keep PR-sized commits where possible.
- Never mark later phases complete based on stubs/placeholders.
- If a requirement is blocked, explain why and propose the smallest safe alternative.
