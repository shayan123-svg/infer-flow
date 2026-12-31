#!/usr/bin/env bash
# Backup local InferFlow PostgreSQL database using pg_dump inside Compose or host.
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
mkdir -p "${BACKUP_DIR}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/inferflow_${TIMESTAMP}.sql.gz"

POSTGRES_USER="${POSTGRES_USER:-inferflow}"
POSTGRES_DB="${POSTGRES_DB:-inferflow}"

docker compose exec -T postgres pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" --clean --if-exists | gzip > "${OUT_FILE}"
echo "Backup written to ${OUT_FILE}"
