FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends cron && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY ops/scheduler/crontab /etc/bloodbridge.crontab
RUN crontab /etc/bloodbridge.crontab

# Save the environment for cron, run the jobs once at start, then every 5 minutes.
CMD ["sh", "-c", "umask 077 && export -p > /etc/bloodbridge.env && python manage.py run_scheduled_jobs && exec cron -f"]
