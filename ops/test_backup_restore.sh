#!/usr/bin/env sh
# T-23: back up the live database, restore into an empty one, compare every table row by row.
# Usage: sh ops/test_backup_restore.sh     (the stack must be running)
set -eu
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1
TEST_DB=bloodbridge_restore_test
in_backup() { docker compose exec -T backup sh -c "$1"; }
sql() { in_backup "PGPASSWORD=\$POSTGRES_PASSWORD psql -X -At -v ON_ERROR_STOP=1 -h postgres -U \$POSTGRES_USER -d $1 -c \"$2\""; }

echo "T-23 started $(date -u +%Y-%m-%dT%H:%M:%SZ)"
docker compose stop scheduler api >/dev/null 2>&1   # no writes while comparing
trap 'docker compose start api scheduler >/dev/null 2>&1 || echo "WARNING: api or scheduler did not start again"' EXIT

in_backup "sh /backup.sh"
FILE="$(in_backup 'ls -t /backups/bloodbridge_*.sql.gz | head -1' | tr -d '\r')"
sql postgres "DROP DATABASE IF EXISTS $TEST_DB" >/dev/null
sql postgres "CREATE DATABASE $TEST_DB" >/dev/null
START=$(date +%s)
in_backup "TARGET_DB=$TEST_DB sh /restore.sh $FILE"
echo "Restore time: $(( $(date +%s) - START )) s"

FAILED=0
LIVE="$(in_backup 'echo $POSTGRES_DB' | tr -d '\r')"
for T in $(sql "$LIVE" "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY 1" | tr -d '\r'); do
  Q="SELECT count(*) || ' rows, md5 ' || coalesce(md5(string_agg(t::text, '|' ORDER BY t::text)), 'empty') FROM $T t"
  A="$(sql "$LIVE" "$Q")"; B="$(sql "$TEST_DB" "$Q")"
  if [ "$A" = "$B" ]; then echo "SAME  $T: $A"; else echo "DIFF  $T: $A / $B"; FAILED=1; fi
done
if in_backup "TARGET_DB=$TEST_DB sh /restore.sh $FILE" >/dev/null 2>&1; then
  echo "FAIL  restore overwrote a database that was not empty"; FAILED=1
else
  echo "PASS  restore refuses a database that is not empty"
fi
sql postgres "DROP DATABASE $TEST_DB" >/dev/null
[ $FAILED = 0 ] && echo "T-23 passed" || echo "T-23 FAILED"
exit $FAILED
