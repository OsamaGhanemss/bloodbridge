#!/usr/bin/env sh
# One-command deployment (NFR-10, T-22). Works in Linux, macOS and Git Bash on Windows.
#   sh ops/deploy.sh          sign-in through Keycloak
#   sh ops/deploy.sh --demo   role buttons instead of Keycloak (invented data only)
set -eu
cd "$(dirname "$0")"

MODE=oidc
[ "${1:-}" = "--demo" ] && MODE=mock

if [ ! -f .env ]; then
  secret() { openssl rand -hex 32; }
  FERNET="$(openssl rand -base64 32 | tr '+/' '-_')"
  sed -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$(secret)|" \
      -e "s|^SECRET_KEY=.*|SECRET_KEY=$(secret)|" \
      -e "s|^FIELD_ENCRYPTION_KEY=.*|FIELD_ENCRYPTION_KEY=$FERNET|" \
      -e "s|^KEYCLOAK_ADMIN_PASSWORD=.*|KEYCLOAK_ADMIN_PASSWORD=$(secret)|" \
      .env.example > .env
  echo "Created ops/.env with new random secrets. Keep a copy of FIELD_ENCRYPTION_KEY: backups cannot be read without it."
fi
sed -e "s|^AUTH_MODE=.*|AUTH_MODE=$MODE|" \
    -e "s|^ALLOW_MOCK_AUTH=.*|ALLOW_MOCK_AUTH=$([ "$MODE" = mock ] && echo 1 || echo 0)|" .env > .env.tmp
mv .env.tmp .env

[ -f nginx/certs/server.crt ] || sh nginx/generate-self-signed-cert.sh

docker compose up --build -d
sh ./smoke_test.sh
