#!/bin/sh
set -eu

if [ "${IBTCM_PUBLIC_MODE:-false}" = "true" ] && [ -z "${IBTCM_SESSION_SECRET:-}" ]; then
    echo "IBTCM9002E IBTCM_SESSION_SECRET is required in public mode" >&2
    exit 78
fi

mkdir -p /data/lab
chown -R ibtcm:ibtcm /data/lab

exec gosu ibtcm python3 -m ibtcm.lab \
    --host 0.0.0.0 \
    --port "${PORT:-8080}" \
    --site /app/site \
    --lab-dir /data/lab
