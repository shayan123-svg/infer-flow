# InferFlow

**A local-first, production-oriented gateway for LLM inference.**

InferFlow gives applications one API for many model providers, both cloud and local. It
chooses a model with policy-driven routing, handles retries and timeouts, caches safely,
and records usage, cost and latency. Core infrastructure runs on your machine with Docker
Compose. Cloud LLM APIs stay optional.

> Status: **Phase 1 foundation.** The FastAPI backend health API and Next.js dashboard shell
> are in place. Model providers, inference routing, request history and benchmarks remain
> later roadmap work.

## Documentation map

The normative specification lives in [`inferflow-project-docs/`](inferflow-project-docs/).
Read it before changing architecture, API contracts or security posture.

| Document | What it covers |
|---|---|
| [`AGENTS.md`](inferflow-project-docs/AGENTS.md) | Working contract and mandatory engineering rules |
| [`PRODUCT_REQUIREMENTS.md`](inferflow-project-docs/PRODUCT_REQUIREMENTS.md) | Scope, personas, functional and non-functional requirements |
| [`ROADMAP.md`](inferflow-project-docs/ROADMAP.md) | Phases 0 to 9 with exit criteria |
| [`agent/IMPLEMENTATION_BACKLOG.md`](inferflow-project-docs/agent/IMPLEMENTATION_BACKLOG.md) | Ordered, task-sized implementation backlog |
| [`docs/architecture/SYSTEM_ARCHITECTURE.md`](inferflow-project-docs/docs/architecture/SYSTEM_ARCHITECTURE.md) | Components, boundaries, request lifecycle, topology |
| [`docs/architecture/ROUTING_ENGINE.md`](inferflow-project-docs/docs/architecture/ROUTING_ENGINE.md) | Hard constraints, scoring, explainability |
| [`docs/architecture/DATA_MODEL.md`](inferflow-project-docs/docs/architecture/DATA_MODEL.md) | Entities, retention, persistence rules |
| [`docs/architecture/CACHING.md`](inferflow-project-docs/docs/architecture/CACHING.md) | Exact and semantic cache behaviour |
| [`docs/architecture/RUST_ENGINE.md`](inferflow-project-docs/docs/architecture/RUST_ENGINE.md) | Rust/PyO3 boundary and benchmark requirements |
| [`docs/architecture/OBSERVABILITY.md`](inferflow-project-docs/docs/architecture/OBSERVABILITY.md) | Logs, metrics, traces, dashboards |
| [`docs/api/API_SPEC.md`](inferflow-project-docs/docs/api/API_SPEC.md) | Versioned API contract |
| [`docs/security/SECURITY.md`](inferflow-project-docs/docs/security/SECURITY.md) | Threat model and mandatory controls |
| [`docs/testing/TEST_STRATEGY.md`](inferflow-project-docs/docs/testing/TEST_STRATEGY.md) | Test pyramid and acceptance gates |
| [`docs/deployment/LOCAL_DEPLOYMENT.md`](inferflow-project-docs/docs/deployment/LOCAL_DEPLOYMENT.md) | Local and production-like Compose profiles |
| [`docs/operations/OPERATIONS.md`](inferflow-project-docs/docs/operations/OPERATIONS.md) | Backups, recovery, release checklist |

Repository-level records created in Phase 0:

| Document | What it covers |
|---|---|
| [`docs/decisions/ADR-001-modular-monolith.md`](docs/decisions/ADR-001-modular-monolith.md) | Canonical copy: modular monolith plus separate worker |
| [`docs/decisions/ADR-002-supabase-phase2-compatibility.md`](docs/decisions/ADR-002-supabase-phase2-compatibility.md) | Configurable `DATABASE_URL`; Supabase Postgres in Phase 2, no mandatory cloud |
| [`docs/architecture/DECISION_LOG.md`](docs/architecture/DECISION_LOG.md) | Index of accepted and pending decisions |
| [`docs/PHASE_0_1_RECON_REPORT.md`](docs/PHASE_0_1_RECON_REPORT.md) | Task 0.1 reconnaissance findings and environment verification |

## Repository layout

```text
infer-flow/
├── backend/                  # FastAPI app, domain modules, tests   (Phase 1)
├── frontend/                 # Next.js App Router dashboard        (Phase 1)
├── infra/                    # Compose overrides, DB init scripts  (Phase 1)
├── docs/                     # Repository-level decisions and reports
│   ├── architecture/         # DECISION_LOG.md
│   ├── decisions/            # ADR-001, ADR-002
│   └── PHASE_0_1_RECON_REPORT.md
├── inferflow-project-docs/   # Normative specification (read-only source of truth)
├── docker-compose.yml        # Postgres + pgvector, Redis            (Phase 1)
├── Makefile                  # Developer entry points
├── .env.example              # Placeholders only, never real secrets
└── .gitignore
```

The backend and frontend are early foundations; the main product API and model workflows
are not implemented yet.

## Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Git | any recent | |
| Docker Engine + Compose plugin | Docker 29.x verified | Runs Postgres and Redis |
| Python | 3.12+ | `uv` manages the interpreter |
| uv | 0.13+ | Backend package and virtualenv manager |
| Node.js | 22 LTS or newer | Frontend runtime |
| pnpm | 10+ | Frontend package manager |
| Rust stable | Phase 6 only | Not needed before the Rust extension |

## Local setup

```bash
# 1. Local environment (development placeholders only)
cp .env.example .env
cp .env.example backend/.env
cp frontend/.env.example frontend/.env.local

# 2. Local infrastructure: Postgres + pgvector, Redis
make infra-up

# 3. Install dependencies once
cd backend && uv sync --locked
cd ../frontend && pnpm install --frozen-lockfile
cd ..

# 4. Start backend and frontend in separate terminals
make backend
make frontend
```

The dashboard runs at `http://localhost:3000`. The interactive Swagger API page is at
`http://127.0.0.1:8000/docs`; the OpenAPI JSON is at `/openapi.json`. FastAPI serves these
pages by default, and the current health endpoints are listed there.

Run `make help` for the full target list.

| Target | Purpose |
|---|---|
| `make help` | List every target |
| `make infra-up` | Start Postgres + Redis containers |
| `make infra-down` | Stop and remove them |
| `make infra-logs` | Follow infrastructure logs |
| `make backend` | Run the FastAPI dev server with `uv` |
| `make frontend` | Run the Next.js dev server with `pnpm` |
| `make test` | Backend `pytest` and frontend tests |
| `make lint` | Backend `ruff` and frontend ESLint |
| `make typecheck` | Backend `mypy` and frontend `tsc` |
| `make check` | Lint, type-check and test |

## Database: local now, Supabase later

- **Phase 0 and Phase 1** use a local PostgreSQL container with the `pgvector`
  extension. `DATABASE_URL` in `.env.example` already points at
  `127.0.0.1:5432`.
- **Phase 2** adds Supabase compatibility. The same `DATABASE_URL` setting accepts a
  Supabase Postgres connection string, so teams can move to managed Postgres without
  code changes. Supabase is never a mandatory dependency: core operation stays local.
- **AI provider keys** (OpenAI-compatible, Gemini, OpenRouter, Ollama) are optional and
  configured through the control plane, not required for startup.

See [ADR-002](docs/decisions/ADR-002-supabase-phase2-compatibility.md).

## Security ground rules

- Never commit `.env`, credentials, database dumps or captured prompts.
- Only `.env.example` with placeholders is tracked.
- Bind database and cache ports to localhost only.
- Provider credentials are encrypted at rest and never returned by APIs.

## Suggested first milestone

A local user posts to `POST /v1/chat/completions`, InferFlow validates the request,
selects a model through deterministic routing, calls a provider adapter, returns or
streams the response, and records request, attempt, usage and latency metadata. A minimal
dashboard shows health and recent requests.
