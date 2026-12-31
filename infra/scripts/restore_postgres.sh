#!/usr/bin/env bash
# Restore InferFlow PostgreSQL database from a gzipped pg_dump archive.
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <path-to-backup.sql.gz>" >&2
  exit 1
fi

BACKUP_FILE="$1"
if [ ! -f "${BACKUP_FILE}" ]; then
  echo "Backup file not found: ${BACKUP_FILE}" >&2
  exit 1
fi

POSTGRES_USER="${POSTGRES_USER:-inferflow}"
POSTGRES_DB="${POSTGRES_DB:-inferflow}"

gunzip -c "${BACKUP_FILE}" | docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER}" -d "${POSTGRES_DB}"
echo "Restore completed from ${BACKUP_FILE}"
