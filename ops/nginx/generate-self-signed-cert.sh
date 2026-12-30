#!/usr/bin/env sh
set -eu

DIR="$(dirname "$0")/certs"
mkdir -p "$DIR"
# MSYS_NO_PATHCONV: stops Git Bash on Windows from rewriting "/CN=..." into a file path
MSYS_NO_PATHCONV=1 openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "$DIR/server.key" -out "$DIR/server.crt" \
  -subj "/CN=localhost/O=BloodBridge Dev" -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
echo "Self-signed TLS certificate written to ops/nginx/certs/"
