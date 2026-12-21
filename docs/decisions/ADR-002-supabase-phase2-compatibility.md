# ADR-002: Local Postgres First, Supabase-Compatible in Phase 2

- Status: Accepted
- Date: 2026-12-21
- Supersedes: none
- Related: [ADR-001](ADR-001-modular-monolith.md)

## Context

InferFlow is local-first. Phase 0 and Phase 1 must run entirely on a developer machine
with PostgreSQL and the `pgvector` extension in Docker Compose. No cloud account may be
required to start, test or use core functionality.

Some teams will later want managed Postgres instead of operating their own database.
Supabase provides hosted PostgreSQL (with `pgvector`) and an optional surrounding
platform. Adopting Supabase-specific SDKs or auth as a foundation would make a cloud
provider mandatory and couple persistence to a vendor.

## Decision

1. Use standard PostgreSQL with the `pgvector` extension as the only database contract.
2. Keep the database location fully configurable through a single `DATABASE_URL`
   environment variable (SQLAlchemy async, `asyncpg` driver).
3. Phase 0 and Phase 1 default to local Compose Postgres:
   `postgresql+asyncpg://inferflow:<local-password>@127.0.0.1:5432/inferflow`.
4. Phase 2 adds Supabase compatibility: a Supabase Postgres connection string can be
   placed in `DATABASE_URL` without application code changes. SSL settings stay
   configurable (for example `DATABASE_SSL_MODE=require`).
5. Supabase is optional. No Supabase SDK, Supabase Auth or Supabase Storage becomes
   required for core operation. Identity, credential encryption, audit and usage data
   remain InferFlow-owned tables managed by Alembic.
6. Any Supabase-specific integration later (for example, optional auth federation)
   requires its own ADR and must degrade cleanly to local mode.

## Consequences

Positive:
- Local development and tests need no cloud account.
- Managed Postgres can be adopted by changing configuration, not code.
- Alembic migrations remain the single schema source of truth in both modes.
- `pgvector` works locally and on Supabase, so semantic cache work is portable.

Negative:
- Connection-string differences (SSL mode, pooling, prepared statements) must be
  handled through configuration and tested against both targets.
- Supabase platform features outside plain Postgres are not available unless
  explicitly integrated later.
- Managed-database pooling limits may require a pooler URL in Phase 2.

## Revisit when

- Phase 2 persistence work starts and a Supabase connection string is validated against
  the Alembic migration chain.
- Pooling or SSL requirements differ enough to need extra settings.
- A Supabase-specific feature is proposed as more than an optional adapter.
