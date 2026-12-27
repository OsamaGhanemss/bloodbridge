FROM python:3.13-slim

RUN apt-get update && apt-get install -y --no-install-recommends cron && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY ops/scheduler/crontab /etc/cron.d/bloodbridge
RUN chmod 0644 /etc/cron.d/bloodbridge && crontab /etc/cron.d/bloodbridge

CMD ["cron", "-f"]
