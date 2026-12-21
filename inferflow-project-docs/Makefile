.PHONY: help infra-up infra-down backend frontend test

help:
	@echo "Targets: infra-up infra-down backend frontend test"

infra-up:
	docker compose up -d postgres redis

infra-down:
	docker compose stop

backend:
	cd backend && uv run fastapi dev app/main.py

frontend:
	cd frontend && pnpm dev

test:
	cd backend && uv run pytest
