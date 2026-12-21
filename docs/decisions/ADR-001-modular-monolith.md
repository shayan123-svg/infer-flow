# ADR-001: Modular Monolith with Separate Worker Process

- Status: Accepted
- Date: 2026-12-21

## Context

InferFlow requires several domains: gateway, routing, providers, cache, usage, agents, analytics and administration. Starting with distributed microservices would add network, deployment and consistency complexity before workload and scaling requirements are known.

## Decision

Implement a modular monolith in Python/FastAPI with strict internal module boundaries and a separately runnable worker process using the same backend package. Deploy Postgres and Redis as local infrastructure. Integrate Rust as an in-process Python extension.

## Consequences

Positive:
- Easier local setup and debugging.
- Lower operational complexity.
- Shared typed domain contracts.
- Easier transactional persistence.
- Worker can scale separately later.

Negative:
- Modules share a process in API deployment.
- Requires discipline to prevent cross-module coupling.
- Some components cannot scale independently until extracted.

## Revisit when

- Profiling shows a component needs independent scaling.
- A failure domain must be isolated.
- Separate teams need independent ownership/release.
- Deployment constraints justify network boundaries.
