#!/usr/bin/env sh
# Restore a backup into an EMPTY database. Set TARGET_DB to restore beside the live one.
set -eu

if [ $# -ne 1 ]; then
  echo "Usage: [TARGET_DB=name] $0 <path-to-bloodbridge_*.sql.gz>"
  exit 1
fi

BACKUP_FILE="$1"
DB="${TARGET_DB:-${POSTGRES_DB:-bloodbridge}}"
export PGPASSWORD="${POSTGRES_PASSWORD}"
run_psql() {
  psql -X -q -v ON_ERROR_STOP=1 -h "${POSTGRES_HOST:-postgres}" -U "${POSTGRES_USER:-bloodbridge}" -d "$DB" "$@"
}

gunzip -t "$BACKUP_FILE"
TABLES="$(run_psql -At -c "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")"
if [ "$TABLES" != "0" ]; then
  echo "Refusing to restore: database '$DB' already has $TABLES tables. Use an empty database." >&2
  exit 1
fi

echo "Restoring $BACKUP_FILE into $DB..."
# One transaction, stop at the first error: the restore is either complete or did not happen.
gunzip -c "$BACKUP_FILE" | run_psql --single-transaction > /dev/null
echo "Restore complete: $(run_psql -At -c 'SELECT (SELECT count(*) FROM bb_donor) || $$ donors, $$ || (SELECT count(*) FROM bb_unit) || $$ units, $$ || (SELECT count(*) FROM bb_request) || $$ requests, $$ || (SELECT count(*) FROM bb_audit_entry) || $$ audit entries$$')"
