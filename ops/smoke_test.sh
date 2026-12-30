#!/usr/bin/env sh
# Smoke test of a deployed stack (T-22). Usage: sh ops/smoke_test.sh [https://host]
set -u
BASE="${1:-https://localhost}"
HTTP_BASE="$(echo "$BASE" | sed 's/^https/http/')"
FAILED=0

code() { curl -ks -o /dev/null -w '%{http_code}' --max-time 10 "$@"; }
check() { # name expected actual
  if [ "$2" = "$3" ]; then echo "PASS  $1 ($3)"; else echo "FAIL  $1: expected $2, got $3"; FAILED=1; fi
}

printf 'Waiting for %s ' "$BASE"
i=0
until [ "$(code "$BASE/api/health")" = 200 ]; do
  i=$((i + 1)); [ $i -ge 90 ] && { echo " no answer after 3 minutes"; exit 1; }
  printf '.'; sleep 2
done
echo

check "HTTP redirects to HTTPS" 301 "$(code "$HTTP_BASE/")"
check "Web app is served" 200 "$(code "$BASE/")"
check "API health" 200 "$(code "$BASE/api/health")"
check "API refuses a call without a token" 401 "$(code "$BASE/api/dashboard/stock")"
check "HSTS header" 1 "$(curl -ksI --max-time 10 "$BASE/" | grep -ci '^strict-transport-security')"

MOCK="$(code -X POST -H 'Content-Type: application/json' -d '{"role":"bank_officer"}' "$BASE/api/auth/mock-token")"
if [ "$MOCK" = 200 ]; then
  echo "INFO  Demo sign-in is on (invented data only)"
  TOKEN="$(curl -ks -X POST -H 'Content-Type: application/json' -d '{"role":"bank_officer"}' "$BASE/api/auth/mock-token" | sed 's/.*"access_token":"\([^"]*\)".*/\1/')"
  STOCK="$(curl -ks -H "Authorization: Bearer $TOKEN" "$BASE/api/dashboard/stock")"
  check "Dashboard has 8 blood groups" 8 "$(echo "$STOCK" | grep -o '"blood_group"' | wc -l | tr -d ' ')"
  check "Scheduler heartbeat is fresh" 1 "$(echo "$STOCK" | grep -c '"stale":false')"
else
  check "Demo sign-in is off" 404 "$MOCK"
  i=0
  until [ "$(code "$BASE/realms/bloodbridge/.well-known/openid-configuration")" = 200 ] || [ $i -ge 60 ]; do i=$((i + 1)); sleep 3; done
  ISS="$(curl -ks --max-time 10 "$BASE/realms/bloodbridge/.well-known/openid-configuration" | sed 's/.*"issuer":"\([^"]*\)".*/\1/')"
  check "Keycloak issuer" "$BASE/realms/bloodbridge" "$ISS"
fi

[ $FAILED = 0 ] && echo "Smoke test passed" || echo "Smoke test FAILED"
exit $FAILED
