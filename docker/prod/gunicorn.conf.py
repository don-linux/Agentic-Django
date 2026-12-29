# ruff: noqa: INP001
"""
Gunicorn settings for the production container.

Every option lives here; start.sh passes only the app and this file. Values that
depend on the server come from DOCKER_PROD_DJANGO_GUNICORN_* (docker/prod/.env).
"""

from __future__ import annotations

import logging
import os
from collections.abc import Mapping
from typing import override


def _int_env(name: str, default: int) -> int:
    # An unset or empty variable keeps the default.
    return int(os.environ.get(name) or default)


# No bind: Gunicorn listens on 0.0.0.0:$PORT, which the image sets to 8000 and some
# platforms to another value.
# Named, or one thread would turn it into a sync worker, whose timeout ends requests.
worker_class = "gthread"
workers = _int_env("DOCKER_PROD_DJANGO_GUNICORN_WORKERS", 3)
threads = _int_env("DOCKER_PROD_DJANGO_GUNICORN_THREADS", 3)
# This restarts a worker that stops heartbeating;
# it is not a per-request limit. PostgreSQL's statement timeout bounds each query.
timeout = _int_env("DOCKER_PROD_DJANGO_GUNICORN_TIMEOUT", 30)
# Seconds in-flight requests get after SIGTERM. Keep it below stop_grace_period in
# docker/prod/compose.yaml (30s), or Docker kills workers mid-request.
graceful_timeout = _int_env("DOCKER_PROD_DJANGO_GUNICORN_GRACEFUL_TIMEOUT", 25)
keepalive = 5
# Request line and header limits: gunicorn's own defaults, pinned so an upgrade
# cannot widen them. A longer request line gets 414, and more headers or a longer
# one get 431, before Django runs. The proxy and DATA_UPLOAD_MAX_MEMORY_SIZE cap
# body sizes.
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190
# Recycle a worker after about 1000 requests, jittered so they do not restart
# together: caps slow memory growth.
max_requests = 1000
max_requests_jitter = 100
# The worker heartbeat file goes to a tmpfs, not the image's disk.
worker_tmp_dir = "/dev/shm"  # noqa: S108
accesslog = "-"
errorlog = "-"
# No gunicornc control socket: nothing uses it, and it needs a writable $HOME.
control_socket_disable = True

# The peer is always the Docker gateway: log the client from X-Forwarded-For and
# the response's request id. See docs/deploy.md#gunicorn.
access_log_format = (
    '%({x-forwarded-for}i)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s %(D)sus '
    '"%(f)s" "%(a)s" rid=%({x-request-id}o)s'
)


# The request lines of the probes, without the protocol.
_PROBE_REQUESTS = frozenset(
    f"{method} {path}"
    for method in ("GET", "HEAD")
    for path in ("/health/", "/health/live/")
)


class SkipHealthAccessLog(logging.Filter):
    """
    Drop the readiness and liveness probes from the access log.

    gunicorn logs each request with its atoms as the record's arguments; only the
    request line (the "r" atom) is compared. The whole line would also hold the
    User-Agent, the Referer and X-Forwarded-For, where a client could write a
    probe's request line to keep its own request out of the log.
    """

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        atoms = record.args
        if not isinstance(atoms, Mapping):
            return True
        request_line = atoms["r"]
        return not (
            isinstance(request_line, str)
            and request_line.rpartition(" ")[0] in _PROBE_REQUESTS
        )


# DJANGO_LOG_FORMAT=json (production's default, config/settings/env.py) makes
# gunicorn's own lines JSON too, so the container writes one format: the access
# log through core.logging.AccessJsonFormatter, the error log through Django's
# JsonFormatter. text keeps gunicorn's lines and access_log_format above.
LOG_FORMAT = os.environ.get("DJANGO_LOG_FORMAT") or "json"
if LOG_FORMAT == "json":
    _release = os.environ.get("APP_RELEASE") or None
    logconfig_dict = {
        "formatters": {
            "json": {"()": "core.logging.JsonFormatter", "release": _release},
            "access_json": {
                "()": "core.logging.AccessJsonFormatter",
                "release": _release,
            },
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "stream": "ext://sys.stdout",
            },
            "error_console": {
                "class": "logging.StreamHandler",
                "formatter": "json",
                "stream": "ext://sys.stderr",
            },
            "access_console": {
                "class": "logging.StreamHandler",
                "formatter": "access_json",
                "stream": "ext://sys.stdout",
            },
        },
        "loggers": {
            "gunicorn.error": {
                "level": "INFO",
                "handlers": ["error_console"],
                "propagate": False,
            },
            "gunicorn.access": {
                "level": "INFO",
                "handlers": ["access_console"],
                "propagate": False,
            },
        },
    }


def on_starting(_server: object) -> None:
    logging.getLogger("gunicorn.access").addFilter(SkipHealthAccessLog())
