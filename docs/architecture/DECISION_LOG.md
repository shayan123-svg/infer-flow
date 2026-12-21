# Architecture Decision Log

Repository-level index of architecture decisions. Each accepted entry links to its ADR.

| ID | Decision | Status | Date | ADR |
|---|---|---|---|---|
| ADR-001 | Modular monolith with separate worker process | Accepted | 2026-12-21 | [ADR-001](../decisions/ADR-001-modular-monolith.md) |
| ADR-002 | Local Postgres + pgvector first; configurable `DATABASE_URL` for Supabase-compatible Phase 2 | Accepted | 2026-12-21 | [ADR-002](../decisions/ADR-002-supabase-phase2-compatibility.md) |

## Source documentation

The full project specification lives in `inferflow-project-docs/`. Its own
[`DECISION_LOG.md`](../../inferflow-project-docs/docs/architecture/DECISION_LOG.md)
pre-listed three planned decisions using the numbers ADR-002, ADR-003 and ADR-004.
Because this repository-level ADR-002 is now assigned to Supabase compatibility,
those not-yet-written decisions will be filed as:

| Planned decision | Reserved ID | Status |
|---|---|---|
| Deterministic routing is default; agents are advisory | ADR-003 | Planned, ADR required before implementation |
| Rust embedded through PyO3, not a network service | ADR-004 | Planned, ADR required before Rust integration |
| Semantic cache disabled by default | ADR-005 | Planned, ADR required before implementation |

This log is the canonical numbering for repository-level ADRs from Phase 0 onward.
