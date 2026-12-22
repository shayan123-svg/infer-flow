# InferFlow Project Progress

_Last checked: 22 Dec 2026, 17:15 PKT (UTC+5). Source: local git state, frontend build/test verification, and GitHub (PRs, branches, Actions)._

## Current snapshot

- **Local Phase 2 landing page (`feat/phase2-landing-page`):** Local-only (uncommitted, not pushed, not merged). Upgraded `/` across all 5 vertical 3D pipeline sections (`Hero`, `Provider Connection`, `Security`, `Intelligent Routing`, `One API`), and tuned Section 05 to match `frame_010.png`: centered `InferFlow Console` preview directly below the machined square microchip and vertical coral laser, peeking Section 04 pedestals along the top rim, crisp right-side BYOK copy and CTA unobstructed by foreground layers, SVG fractal-turbulence cumulus cloud bank + volumetric GLSL rising mist along the bottom and lower edges, and accurate tall-section scroll stops for mobile Section 05. `/overview` live backend health dashboard remains intact. Verified after final edits: `pnpm lint`, `pnpm typecheck`, `pnpm test` (`4` files, `16/16`), `pnpm build`, and Playwright Chromium SwiftShader screenshots (`05-dashboard.png`, `06-mobile-top.png`, `07-reduced-motion.png`, `08-mobile-dashboard.png`) with zero console/page errors and zero mobile overflow (`01-hero.png`–`04-routing.png` were verified prior to the final Section 05 / scroll-stop polish).
- **GitHub `main`:** `4741a23`, merge of PR #6. The local `main` branch still matches `origin/main`.
- **Runnable local branch:** `local/run-ready` at `8cc4de8`, based on current `main` plus the backend logging/error hardening change cherry-picked from `042bdc7`. This branch is local only and is not pushed.
- **Dependencies and environment:** Backend dependencies installed with `uv sync --locked`; frontend packages installed with `pnpm install --frozen-lockfile`. Local `.env`, `backend/.env`, and `frontend/.env.local` were copied from the committed templates and are ignored by Git.
- **Local launch check:** `make backend` now uses the installed Uvicorn server and served `/docs` and `/health/live` with HTTP 200. The frontend dev server also served `/` with HTTP 200. Both were stopped after the check.
- **GitHub PRs:** 7 opened, 6 merged, 1 open: [PR #7](https://github.com/shayan123-svg/infer-flow/pull/7), for backend logging/error hardening.
- **GitHub CI:** all 3 checks on PR #7 succeeded (backend, infra, frontend). The 8 earlier recorded workflow runs also succeeded overall. PR #3 has no checks recorded (it merged before the CI workflow landed; PR #1 also has none).
- **Swagger:** FastAPI's interactive docs at `/docs` and schema at `/openapi.json` both returned HTTP 200 locally. The dev servers were stopped after this smoke check.

## Merged pull requests

| PR | What landed | Merge commit | Merged (PKT) |
|---|---|---|---|
| [#1](https://github.com/shayan123-svg/infer-flow/pull/1) | Phase 0 foundation: docs, ADRs, recon report, root repo config | `76cea0a` | 11:11:46 |
| [#2](https://github.com/shayan123-svg/infer-flow/pull/2) | Local Docker Compose stack (Postgres + pgvector, Redis) and CI baseline | `0879d8c` | 11:15:05 |
| [#3](https://github.com/shayan123-svg/infer-flow/pull/3) | Phase 1 backend: FastAPI skeleton, SQLAlchemy/Alembic foundation | `a4121d0` | 11:14:43 |
| [#4](https://github.com/shayan123-svg/infer-flow/pull/4) | Phase 1 frontend: accessible dashboard shell | `f59f10f` | 11:16:02 |
| [#5](https://github.com/shayan123-svg/infer-flow/pull/5) | Redis auth fix: `.env.example` `REDIS_URL` now uses the Compose Redis password | `ee2689d` | 11:20:04 |
| [#6](https://github.com/shayan123-svg/infer-flow/pull/6) | Frontend health fix: reads the backend's real readiness payload | `4741a23` | 11:29:12 |

## Feature areas present on `main`

- **Project foundation:** specification docs, repository README/Makefile/`.env.example`, decision records (modular monolith; optional Supabase-compatible Postgres in Phase 2) and a Phase 0/1 reconnaissance report.
- **Local infrastructure:** Docker Compose runs PostgreSQL 16 with pgvector and Redis 7.4 with password auth, healthchecks and persistent volumes, bound to `127.0.0.1` only. Database init script enables the `vector` extension.
- **CI:** GitHub Actions workflow with `infra-check`, `backend-ci` and `frontend-ci` jobs.
- **Backend:** FastAPI app with settings, request-ID and body-limit middleware, structured logging with redaction, error handling, async SQLAlchemy session setup, Alembic migrations scaffold, and Redis client. Health endpoints: `/health/live` (process alive) and `/health/ready` (checks Postgres and Redis, returns 503 with per-dependency `checks` when either is unavailable). Backend tests are present.
- **Frontend:** Next.js App Router dashboard with an Overview page, skip link and accessible navigation. The health panel calls the live and ready endpoints and shows healthy, degraded or unavailable. Models, Providers, Routing, Requests and Benchmarks are shown as "Soon" / "Not yet implemented". Frontend tests are present.

## Remaining branches, PRs and actions

- **Backend hardening PR:** [PR #7](https://github.com/shayan123-svg/infer-flow/pull/7) is open and CI is green. It covers `042bdc7` (redaction of quoted/JSON secrets, request IDs on unhandled-error logs, and normalized JSON for rejected Host headers). Awaiting Shayan's review and merge.
- **Local run branch:** `local/run-ready` contains the backend hardening patch, local environment files, updated README instructions, and the Makefile launcher fix. It is not pushed; `main` remains aligned with `origin/main`.
- **Already-merged branches still on GitHub (optional cleanup):** `feat/phase0-foundation` (`dd59f30`), `feat/phase1-frontend` (`e5034da`), `feat/phase1-infra-ci` (`cd3c91b`), `fix/env-redis-auth` (`e110c17`), `fix/frontend-health-contract` (`5326648`). Each is fully contained in `main`.
- **Next product work:** the app is still at Phase 1 foundations. Dashboard areas for models, providers, routing, requests and benchmarks are placeholders, and later roadmap phases (2–9) are not present in the code yet.
- **Local setup files:** README now has current Phase 1 status, dependency setup, run commands, and the Swagger URL. Makefile's backend target uses Uvicorn because the FastAPI CLI is not installed by the declared dependencies. These local edits are not part of PR #7.

## What was not verified

- No test suite was run in this setup turn. The backend and frontend dev servers each started and served their pages successfully, then were stopped. Docker Compose infrastructure was not started; `/health/ready` needs PostgreSQL and Redis running to report healthy. `pnpm install` skipped its optional `sharp` native build, but the frontend dev server started successfully.
- Only local git metadata and GitHub PR/branch/Actions data were checked. No deployment or external environment was inspected.
- Existing worktrees under `/home/shayan/Work/infer-flow-wt/` were not modified.
