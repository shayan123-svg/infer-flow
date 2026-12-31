# InferFlow root Makefile
#
# Local-first developer entry points. Backend commands use `uv` (Python 3.12+),
# frontend commands use `pnpm` (Node 22+). Infrastructure uses Docker Compose.
#
# Run `make help` to list targets.

SHELL := /bin/bash
.DEFAULT_GOAL := help

BACKEND_DIR  := backend
FRONTEND_DIR := frontend
COMPOSE_FILE := docker-compose.yml

.PHONY: help infra-up infra-down infra-logs backend worker migrate rust-build rust-test rust-bench frontend test lint typecheck check

## ---------------------------------------------------------------------------
## Help
## ---------------------------------------------------------------------------

help: ## Show this help
	@echo "InferFlow developer commands"
	@echo
	@grep -hE '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  %-14s %s\n", $$1, $$2}'
	@echo
	@echo "First run: cp .env.example .env, then make infra-up"

## ---------------------------------------------------------------------------
## Infrastructure (PostgreSQL + pgvector, Redis)
## ---------------------------------------------------------------------------

infra-up: ## Start local Postgres + Redis via Docker Compose
	@test -f $(COMPOSE_FILE) || { echo "error: $(COMPOSE_FILE) not found (provided by the Phase 1 infra task)."; exit 1; }
	docker compose up -d postgres redis

infra-down: ## Stop and remove local infrastructure containers
	@test -f $(COMPOSE_FILE) || { echo "error: $(COMPOSE_FILE) not found (provided by the Phase 1 infra task)."; exit 1; }
	docker compose down

infra-logs: ## Follow logs for local infrastructure containers
	@test -f $(COMPOSE_FILE) || { echo "error: $(COMPOSE_FILE) not found (provided by the Phase 1 infra task)."; exit 1; }
	docker compose logs -f postgres redis

## ---------------------------------------------------------------------------
## Applications
## ---------------------------------------------------------------------------

backend: ## Run the FastAPI dev server (uv)
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found (provided by the Phase 1 backend task)."; exit 1; }
	cd $(BACKEND_DIR) && uv run uvicorn app.main:app --reload

worker: ## Run the background worker process (uv)
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found."; exit 1; }
	cd $(BACKEND_DIR) && uv run python -m app.workers.main

migrate: ## Apply database migrations via Alembic (uv)
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found."; exit 1; }
	cd $(BACKEND_DIR) && uv run alembic upgrade head

rust-build: ## Build and install the PyO3 Rust native extension into backend/.venv
	cd $(BACKEND_DIR) && uv run maturin develop --release --manifest-path ../rust/inferflow_engine/Cargo.toml

rust-test: ## Run Rust fmt, clippy, unit tests, and cross-language parity tests
	cd rust/inferflow_engine && PYO3_PYTHON="$(CURDIR)/backend/.venv/bin/python" cargo fmt --check && PYO3_PYTHON="$(CURDIR)/backend/.venv/bin/python" cargo clippy --all-targets -- -D warnings && PYO3_PYTHON="$(CURDIR)/backend/.venv/bin/python" cargo test
	cd $(BACKEND_DIR) && uv run pytest -v tests/test_rust_engine.py

rust-bench: ## Benchmark pure-Python reference vs PyO3 Rust native extension
	cd $(BACKEND_DIR) && PYTHONPATH=. uv run python scripts/benchmark_rust_engine.py

frontend: ## Run the Next.js dev server (pnpm)
	@test -d $(FRONTEND_DIR) || { echo "error: $(FRONTEND_DIR)/ not found (provided by the Phase 1 frontend task)."; exit 1; }
	cd $(FRONTEND_DIR) && pnpm dev

## ---------------------------------------------------------------------------
## Quality gates
## ---------------------------------------------------------------------------

test: ## Run backend and frontend tests
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found (provided by the Phase 1 backend task)."; exit 1; }
	cd $(BACKEND_DIR) && uv run pytest
	@test -d $(FRONTEND_DIR) || { echo "error: $(FRONTEND_DIR)/ not found (provided by the Phase 1 frontend task)."; exit 1; }
	cd $(FRONTEND_DIR) && pnpm test

lint: ## Lint backend (ruff) and frontend (eslint)
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found (provided by the Phase 1 backend task)."; exit 1; }
	cd $(BACKEND_DIR) && uv run ruff check . && uv run ruff format --check .
	@test -d $(FRONTEND_DIR) || { echo "error: $(FRONTEND_DIR)/ not found (provided by the Phase 1 frontend task)."; exit 1; }
	cd $(FRONTEND_DIR) && pnpm lint

typecheck: ## Type-check backend (mypy) and frontend (tsc)
	@test -d $(BACKEND_DIR) || { echo "error: $(BACKEND_DIR)/ not found (provided by the Phase 1 backend task)."; exit 1; }
	cd $(BACKEND_DIR) && uv run mypy app
	@test -d $(FRONTEND_DIR) || { echo "error: $(FRONTEND_DIR)/ not found (provided by the Phase 1 frontend task)."; exit 1; }
	cd $(FRONTEND_DIR) && pnpm typecheck

check: lint typecheck test ## Run every quality gate
