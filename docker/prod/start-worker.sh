#!/bin/sh
set -eu

# Compose pins the module; this also stops a `docker run` or an image ENV
# override from starting production on development settings (DEBUG on, no TLS).
if [ "${DJANGO_SETTINGS_MODULE:-}" != "config.settings.production" ]; then
    echo "DJANGO_SETTINGS_MODULE must be config.settings.production" >&2
    exit 1
fi

# Refuses unsafe hosts and connections (core/checks.py).
# ERROR level, as in start.sh: a deploy warning must not crash-loop the worker.
python manage.py check --deploy --fail-level ERROR

# A task may run one query, or wait inside a transaction, for minutes; a request may
# not. Never 0: a runaway query would keep its connection forever.
export POSTGRES_STATEMENT_TIMEOUT_MS="${CELERY_POSTGRES_STATEMENT_TIMEOUT_MS:-300000}"
export POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS="${CELERY_POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS:-300000}"
# TERM handled as QUIT: running tasks get CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT seconds,
# then go back to the queue. See docs/tasks.md#the-worker-in-production.
export REMAP_SIGTERM=SIGQUIT

# No migrations here: the django service applies them first. --quiet drops the
# banner. See docs/tasks.md#the-worker-in-production.
exec celery --app config --quiet worker \
    --hostname "worker@%h" \
    --loglevel "${CELERY_WORKER_LOG_LEVEL:-INFO}" \
    --without-gossip --without-mingle
