#!/bin/sh
# Runs on every container start: apply migrations, optionally seed demo data, serve.
set -e
cd /app/backend
python manage.py migrate --noinput
if [ "${SEED_DEMO:-0}" = "1" ]; then
  python manage.py seed_demo
fi
# Agent runs make several model calls in one request, so allow a longer timeout.
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT}" --workers "${WEB_CONCURRENCY:-2}" --timeout 120 --access-logfile -
