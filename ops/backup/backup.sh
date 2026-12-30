#!/usr/bin/env sh
set -eu

BACKUP_DIR="${BACKUP_DIR:-/backups}"
mkdir -p "$BACKUP_DIR"
FILE="$BACKUP_DIR/bloodbridge_$(date -u +%Y%m%dT%H%M%SZ).sql.gz"

# pg_dump compresses by itself: with "pg_dump | gzip" a failed dump would still look like a backup.
# The file gets its final name only when it is complete.
PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
  -h "${POSTGRES_HOST:-postgres}" \
  -U "${POSTGRES_USER:-bloodbridge}" \
  -d "${POSTGRES_DB:-bloodbridge}" \
  --compress=gzip:6 -f "$FILE.partial"
mv "$FILE.partial" "$FILE"
echo "Backup saved: $FILE"

# Keep 14 days (56 backups, one every 6 hours)
find "$BACKUP_DIR" -name 'bloodbridge_*.sql.gz' -mtime +14 -delete
