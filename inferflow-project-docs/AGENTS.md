# Instructions for the autonomous coding agent

You are implementing **InferFlow**, a local-first, production-oriented LLM inference gateway. Treat this documentation as the source of truth. Do not silently change architectural decisions or weaken requirements.

## 1. Operating contract

- First inspect the existing repository, runtime, available tools, and Git state. Do not overwrite existing user work.
- Read this file, `README.md`, `PRODUCT_REQUIREMENTS.md`, `ROADMAP.md`, and all relevant architecture/security/testing documents before implementation.
- If the repository is empty, create the structure described in `docs/architecture/SYSTEM_ARCHITECTURE.md`.
- Work in small, reviewable increments. At the start of each phase, summarize the planned files and acceptance criteria. At the end, report files changed, commands run, tests passed/failed, known limitations, and the next task.
- Do not claim a task is complete unless its acceptance criteria are implemented and tested.
- Do not invent API keys, credentials, benchmark results, model capabilities, or provider prices.
- Never commit secrets, `.env` files, database dumps, user prompts, or provider responses.
- Preserve existing code and configuration unless a change is required and explained.
- Prefer straightforward, typed, maintainable code over abstractions without a current use case.
- Do not create microservices merely to appear scalable. Keep a modular monolith plus independently runnable worker process until measured needs justify extraction.
- Do not add dependencies without explaining their purpose.
- Do not use a cloud service as a mandatory dependency. Core local operation must remain possible.

## 2. Product and architectural rules

- Frontend: Next.js App Router, TypeScript, accessible UI.
- Backend: Python 3.12+, FastAPI, Pydantic, SQLAlchemy 2 async, Alembic.
- Python package manager: `uv`.
- Frontend package manager: `pnpm`.
- Database: PostgreSQL with pgvector extension available.
- Cache/coordination: Redis.
- Agent workflows: LangGraph, introduced only when deterministic routing and baseline gateway work.
- Rust: stable Rust, PyO3 and maturin. Rust is embedded in the Python process as a native extension, not initially a separate network service.
- Local model provider: Ollama adapter, optional.
- External provider adapters: OpenAI-compatible API and Google Gemini/OpenRouter where supported by current provider APIs. Keep provider-specific code isolated.
- Infrastructure: Docker Compose; GitHub Actions CI.
- Observability: structured logs, OpenTelemetry-compatible tracing and Prometheus metrics. Grafana is optional in the lightweight profile.

## 3. Mandatory engineering rules

### API and domain
- Use explicit request/response schemas and API versioning.
- Use async I/O for network and database operations where appropriate.
- Enforce request size, context, output-token and timeout limits.
- Use stable internal model IDs and provider adapter interfaces.
- Return normalized errors; do not leak provider secrets or raw stack traces.
- Propagate a request/correlation ID through API, worker, provider attempt and logs.
- Make retries bounded and restricted to retryable failures.
- Respect idempotency keys where the API contract supports them.
- Distinguish provider-reported usage from estimates.

### Routing
- Hard constraints are applied before scoring.
- Deterministic routing is the default and must work without an LLM call.
- Routing score and decision explanation must be persisted or reconstructable.
- Never select a model that violates a hard constraint.
- LangGraph agents can recommend a candidate/strategy; deterministic validation must approve it.
- Do not claim an agent improves routing without evaluation against the deterministic baseline.

### Rust
- Do not move business logic into Rust just for novelty.
- Establish a Python baseline, benchmark representative workloads, then implement the hot path in Rust.
- Keep Python/Rust inputs and outputs typed and validated.
- Test empty, malformed, Unicode, large and adversarial inputs.
- Measure end-to-end benefit, including Python/Rust boundary overhead.
- If Rust does not produce a meaningful benefit, document the result rather than retaining unnecessary complexity.

### Caching and privacy
- Exact cache keys must include tenant, model/provider identity, prompt/system version, generation parameters, relevant headers/options and other response-affecting dimensions.
- Never share cache entries across tenants.
- Semantic cache is disabled by default and must be opt-in per policy.
- Do not semantically cache sensitive, personalized, time-sensitive, random, tool-using or otherwise non-repeatable requests.
- A similarity match is not proof of equivalent intent. Add strict eligibility checks and conservative thresholds.
- Do not persist raw prompt/response content by default. Store metadata and usage; make content logging explicitly configurable with retention controls.

### Security
- Secrets must never be sent to the browser or written to logs.
- Store user API keys as hashes; encrypt provider credentials at rest using authenticated encryption and a key external to the database.
- Use least privilege, tenant-scoped data access, rate limits, request limits and timeouts.
- Do not give agents arbitrary shell, filesystem, SQL, credential, or unrestricted network access.
- Treat user prompts, retrieved documents and model outputs as untrusted data.
- Validate all agent tool arguments and model outputs.
- Do not expose Postgres/Redis/Grafana publicly by default.
- Use non-root containers and pinned/reproducible dependency versions where practical.

## 4. Implementation workflow

For each task:
1. Read the relevant specification.
2. Inspect current code and tests.
3. State a concise implementation plan.
4. Implement the smallest coherent change.
5. Add/update tests.
6. Run formatter, linter, type checks and relevant tests.
7. Update docs/config examples if behavior changes.
8. Report actual results and unresolved risks.

Do not build future phases prematurely. Follow `ROADMAP.md` and `agent/IMPLEMENTATION_BACKLOG.md` in order.

## 5. Definition of done

A task is done only when:
- Acceptance criteria are met.
- Tests cover success and relevant failure paths.
- No secrets or sensitive data are exposed.
- Formatting, linting and type checks pass for touched code.
- Documentation/configuration is updated.
- The implementation is runnable using documented commands.
- The final report distinguishes verified behavior from planned behavior.

## 6. Start here

Begin with **Phase 0: repository reconnaissance and architecture setup**. Do not immediately generate the entire application in one pass. Inspect the workspace, report what exists, then implement the first small milestone from `agent/IMPLEMENTATION_BACKLOG.md`.
