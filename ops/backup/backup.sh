#!/usr/bin/env sh
set -eu

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_DIR="/backups"
mkdir -p "$BACKUP_DIR"

FILE="$BACKUP_DIR/bloodbridge_${TIMESTAMP}.sql.gz"
PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
  -h "${POSTGRES_HOST:-postgres}" \
  -U "${POSTGRES_USER:-bloodbridge}" \
  -d "${POSTGRES_DB:-bloodbridge}" \
  | gzip > "$FILE"

echo "Backup saved: $FILE"
# Retain last 14 days (56 backups at 6-hour interval)
find "$BACKUP_DIR" -name 'bloodbridge_*.sql.gz' -mtime +14 -delete
