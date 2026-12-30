#!/usr/bin/env sh
# Start command of Dockerfile.render: one container runs the API, the web app and the jobs.
set -eu
export ALLOWED_HOSTS="${ALLOWED_HOSTS:-${RENDER_EXTERNAL_HOSTNAME:-localhost},localhost,127.0.0.1}"
if [ -z "${FIELD_ENCRYPTION_KEY:-}" ]; then
  FIELD_ENCRYPTION_KEY="$(python -c 'import base64, hashlib, os; print(base64.urlsafe_b64encode(hashlib.sha256(b"field:" + os.environ["SECRET_KEY"].encode()).digest()).decode())')"
  export FIELD_ENCRYPTION_KEY
fi
python manage.py migrate --noinput
python manage.py seed_data
(while true; do python manage.py run_scheduled_jobs || true; sleep 300; done) &
exec gunicorn bloodbridge.wsgi:application --bind "0.0.0.0:${PORT:-8000}" --workers 2 --threads 4
