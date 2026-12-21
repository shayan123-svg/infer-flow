# Test Strategy

## 1. Principles

Test correctness and failure behavior, not just happy-path HTTP status codes. Use fake/mock providers for deterministic CI; keep a separate opt-in smoke suite for real providers.

## 2. Backend unit tests

- Request schema validation.
- Routing hard constraints and scoring.
- Cost estimation and pricing snapshot logic.
- Provider error classification.
- Retry eligibility and attempt limits.
- Cache key canonicalization.
- Cache eligibility.
- Usage normalization.
- Secret redaction.
- Tenant-scoped repository behavior.

## 3. Integration tests

Use disposable PostgreSQL/Redis instances (e.g. Testcontainers where supported) or a dedicated Compose test profile.
- Alembic migration from empty DB.
- Repository persistence.
- Redis exact cache behavior.
- API + DB + Redis readiness.
- Provider adapter with mocked HTTP server.
- Worker job lifecycle.

## 4. Contract tests

For every provider adapter, test normalized request mapping, response parsing, streaming chunks, usage extraction, timeout, rate limit, authentication failure and malformed response.

## 5. Rust tests

- Unit tests in Rust.
- Python binding integration tests.
- Unicode, empty, malformed, very large and adversarial inputs.
- Property-based tests for canonicalization/hash invariants.
- Fuzz parsers if applicable.

## 6. Frontend tests

- Unit tests for formatting and state logic.
- Component tests for forms, loading/error/empty states and access restrictions.
- Playwright flows for login, provider setup, model list, inference playground and request history.

## 7. AI evaluation

Maintain a versioned synthetic/public task set. Evaluate:
- correct model eligibility;
- task quality using documented evaluator;
- schema validity;
- cost and latency;
- routing overhead;
- agent recommendation validity;
- deterministic fallback behavior.

Do not use an LLM judge as the sole quality signal. Include deterministic checks and human-reviewed samples. Record evaluator/model/version and confidence.

## 8. Load and soak testing

Use k6 or Locust. Test ramp-up, steady state and recovery. Example concurrency stages: 1, 10, 50, 100. These are test scenarios, not capacity promises.

Track p50/p95/p99, error rate, throughput, CPU, RSS, DB pool saturation, Redis memory, queue depth and provider throttling.

## 9. CI gates

- Format/lint.
- Static type checks.
- Backend unit tests.
- Rust tests/build.
- Frontend unit tests and type checks.
- Migration checks.
- Dependency/security scan.
- Docker build.
- Selected integration tests.

Real-provider smoke tests must be opt-in and must not run with personal production credentials in ordinary pull requests.

## 10. Definition of done

A feature is complete only when tests cover success, invalid input, dependency/provider failure, authorization/privacy implications and relevant performance behavior.
