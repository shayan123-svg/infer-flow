# syntax=docker/dockerfile:1.7
#
# Single Dockerfile for the InferFlow application images.
# Compose selects a target per service (see docker-compose.yml):
#   docker build --target backend  -t inferflow-backend:local  .
#   docker build --target frontend -t inferflow-frontend:local --build-arg NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 .
#
# Build context is the repository root so both targets can share one file.

# ---------------------------------------------------------------------------
# Backend: FastAPI on Python 3.12 with pinned runtime requirements
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN groupadd --system inferflow && \
    useradd --system --gid inferflow --create-home --home-dir /home/inferflow inferflow

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app

RUN chown -R inferflow:inferflow /app /home/inferflow

USER inferflow

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ---------------------------------------------------------------------------
# Frontend: Next.js dashboard on Node 22, served as a standalone server
# ---------------------------------------------------------------------------
FROM node:22-bookworm-slim AS frontend-deps

RUN npm install --global pnpm@10.34.10

WORKDIR /app

COPY frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile

FROM node:22-bookworm-slim AS frontend-builder

ENV NEXT_TELEMETRY_DISABLED=1

# NEXT_PUBLIC_* values are inlined by `next build`, so this is a build argument.
ARG NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
ENV NEXT_PUBLIC_API_BASE_URL=${NEXT_PUBLIC_API_BASE_URL}

WORKDIR /app

COPY --from=frontend-deps /app/node_modules ./node_modules
COPY frontend/ ./

RUN ./node_modules/.bin/next build

FROM node:22-bookworm-slim AS frontend

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0 \
    PORT=3000

WORKDIR /app

COPY --from=frontend-builder --chown=node:node /app/public ./public
COPY --from=frontend-builder --chown=node:node /app/.next/standalone ./
COPY --from=frontend-builder --chown=node:node /app/.next/static ./.next/static

USER node

EXPOSE 3000

CMD ["node", "server.js"]
