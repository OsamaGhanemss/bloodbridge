#!/usr/bin/env sh
set -eu

mkdir -p "$(dirname "$0")/certs"
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "$(dirname "$0")/certs/server.key" \
  -out "$(dirname "$0")/certs/server.crt" \
  -subj "/CN=localhost/O=BloodBridge Dev"
echo "Self-signed TLS certificate written to ops/nginx/certs/"
