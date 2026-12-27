#!/usr/bin/env sh
set -eu

if [ $# -lt 1 ]; then
  echo "Usage: $0 <path-to-bloodbridge_*.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
echo "Restoring $BACKUP_FILE into ${POSTGRES_DB:-bloodbridge}..."
gunzip -c "$BACKUP_FILE" | PGPASSWORD="${POSTGRES_PASSWORD}" psql \
  -h "${POSTGRES_HOST:-postgres}" \
  -U "${POSTGRES_USER:-bloodbridge}" \
  -d "${POSTGRES_DB:-bloodbridge}"
echo "Restore complete."
