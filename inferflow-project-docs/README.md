# InferFlow

**Local-first, production-oriented intelligent LLM inference gateway**

InferFlow is an infrastructure platform that exposes a unified API for multiple LLM providers and local models. It applies policy-driven model routing, optional bounded agentic decision support, caching, resilience controls, usage accounting, benchmarking, and observability.

This repository is intended to be implemented by an autonomous coding agent. The normative implementation instructions are in [`AGENTS.md`](AGENTS.md). Start there.

## Product principles

1. Correctness and reliability before cleverness.
2. Deterministic routing is the default. Agents may recommend; validated policy code decides.
3. Python owns orchestration and provider integration.
4. Rust is used only for measured CPU- or memory-sensitive operations.
5. Begin as a modular monolith with separately runnable background workers.
6. Local-first: all core infrastructure runs locally with Docker Compose. External LLM APIs are optional; Ollama is an optional local provider.
7. Never fabricate performance, quality, cost, or benchmark claims.
8. Security, tenant isolation, privacy, and tests are foundational requirements.

## Documentation map

- `AGENTS.md`: instructions and working contract for the coding agent.
- `PRODUCT_REQUIREMENTS.md`: product scope, personas, functional and non-functional requirements.
- `docs/architecture/SYSTEM_ARCHITECTURE.md`: system components, boundaries, flows and deployment topology.
- `docs/architecture/ROUTING_ENGINE.md`: routing policy and scoring specification.
- `docs/architecture/RUST_ENGINE.md`: Rust/Python boundary and benchmark requirements.
- `docs/architecture/DATA_MODEL.md`: database entities and retention.
- `docs/architecture/CACHING.md`: exact and semantic cache behavior.
- `docs/architecture/OBSERVABILITY.md`: logs, metrics, traces and dashboards.
- `docs/security/SECURITY.md`: threat model and mandatory controls.
- `docs/api/API_SPEC.md`: initial API contract.
- `docs/testing/TEST_STRATEGY.md`: testing pyramid and acceptance gates.
- `docs/deployment/LOCAL_DEPLOYMENT.md`: local development and production-like Compose.
- `docs/operations/OPERATIONS.md`: backups, recovery, troubleshooting and release checklist.
- `docs/decisions/ADR-001-modular-monolith.md`: initial architecture decision.
- `ROADMAP.md`: implementation phases and exit criteria.
- `agent/IMPLEMENTATION_BACKLOG.md`: ordered implementation tasks.

## Suggested first milestone

A local user can submit a request to `POST /v1/chat/completions`, InferFlow validates it, selects a configured model using deterministic routing, calls a provider adapter, streams or returns the response, and records request metadata, provider attempt, usage and latency. A minimal dashboard displays health and request history.

## Status

This bundle is a project specification, not an assertion that any implementation or benchmark already exists.
