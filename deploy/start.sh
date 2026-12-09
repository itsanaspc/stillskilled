#!/bin/sh
set -eu

test -s "${FRONTEND_DIST:-/app/dist-release}/index.html"
# A cold start verifies the release without migrating or reseeding the database.
python manage.py prepare_release --check-only
exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-10000}" --workers 1 --worker-class gthread --threads 3 \
    --timeout 90 --graceful-timeout 50 --forwarded-allow-ips="" \
    --access-logfile - --error-logfile - \
    --access-logformat '%(m)s %(U)s %(s)s %(D)s'
