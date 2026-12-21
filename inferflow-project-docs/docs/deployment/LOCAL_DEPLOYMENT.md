# Local Deployment Guide

## 1. Local-first objective

The API, frontend, PostgreSQL, Redis and worker run locally. Cloud LLM APIs are optional outbound integrations. Ollama is an optional local inference provider.

## 2. Prerequisites

- Git
- Docker Engine/Desktop with Compose plugin
- Python 3.12+
- uv
- Node.js 22 LTS
- pnpm
- Rust stable toolchain
- maturin (introduced in Rust phase)

## 3. Environment

Create `.env` from `.env.example`. Use local-only strong random values. Never commit `.env`.

Required configuration should include:
- environment name;
- database URL;
- Redis URL;
- application secret/session key;
- provider encryption key and key version;
- allowed frontend origins;
- log level.

Provider credentials are optional until a provider is configured through the protected control plane.

## 4. Compose profiles

Base profile:
- postgres with pgvector;
- redis.

Application profile:
- api;
- worker;
- frontend.

Optional profile:
- ollama;
- prometheus;
- grafana.

Keep data in named volumes. Provide health checks and startup dependency conditions. Bind host ports to `127.0.0.1` by default.

## 5. Development commands

Exact commands may vary with implementation; document verified commands in the root README and Makefile.

Expected workflow:
1. Start Postgres and Redis with Compose.
2. Run Alembic migrations.
3. Start FastAPI using uv.
4. Start Next.js using pnpm.
5. Start worker when background tasks exist.
6. Run tests and linters.

## 6. Production-like local profile

- Run containers as non-root where possible.
- Set resource limits.
- Use restart policies.
- Do not mount source code into production containers.
- Keep database/cache ports private.
- Use persistent volumes and backup scripts.
- Disable debug mode and verbose sensitive logging.
- Use a separate production `.env`.
- Restrict CORS and trusted hosts.

## 7. Hardware profile

The project should remain usable without a local GPU. Cloud providers may perform inference. Ollama is optional and should use a small quantized model appropriate to available RAM/CPU. Do not automatically download large models during startup.

## 8. Shutdown and data

Document how to stop containers without deleting volumes. Destructive reset commands must be clearly labeled and require explicit operator action.
