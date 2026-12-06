"""
Logging helpers: the request id on every record and an optional JSON format.

See docs/ARCHITECTURE.md#deployment and docs/settings.md#logging.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Mapping
from contextvars import ContextVar
from datetime import UTC
from datetime import datetime
from typing import TYPE_CHECKING
from typing import Final
from typing import override

from django.http import HttpRequest

from core.middleware import NO_REQUEST_ID
from core.middleware import request_id_var
from core.middleware import request_ids
from core.middleware import tag_error_reports

if TYPE_CHECKING:
    from contextvars import Token

# The message header that carries the request id from the web process to the worker.
REQUEST_ID_HEADER = "request_id"
# The Celery task running in this context, as (task id, task name).
task_var: ContextVar[tuple[str, str] | None] = ContextVar("task", default=None)
_task_tokens: dict[str, tuple[Token[str], Token[tuple[str, str] | None]]] = {}

# Attributes every LogRecord has; anything else on a record came from `extra=`.
_STANDARD_ATTRIBUTES = frozenset(
    logging.LogRecord("", 0, "", 0, "", (), None).__dict__,
) | {"message", "asctime", "request_id"}


def bind_task(*, task_id: str, task_name: str, request_id: str | None) -> None:
    """
    Mark the current context as running a task (called when the task starts).

    Its log lines and its Sentry events carry the request id, as a request's
    do; without one, the task id takes its place.
    See docs/ARCHITECTURE.md#deployment.
    """
    if not request_id or request_id == NO_REQUEST_ID:
        request_id = task_id
    _task_tokens[task_id] = (
        request_id_var.set(request_id),
        task_var.set((task_id, task_name)),
    )
    tag_error_reports(request_id)


def unbind_task(*, task_id: str) -> None:
    """Restore what `bind_task` replaced (called when the task ends)."""
    tokens = _task_tokens.pop(task_id, None)
    if tokens is not None:
        request_token, task_token = tokens
        request_id_var.reset(request_token)
        task_var.reset(task_token)


class RequestIdFilter(logging.Filter):
    """Set `record.request_id` from the current request ("-" outside requests)."""

    @override
    def filter(self, record: logging.LogRecord) -> bool:
        request_id = request_id_var.get()
        if request_id == NO_REQUEST_ID:
            # Django logs a 4xx or 5xx response after the middleware returned;
            # the record carries the request (extra={"request": ...}).
            request = getattr(record, "request", None)
            if isinstance(request, HttpRequest):
                request_id = request_ids.get(request, NO_REQUEST_ID)
        record.request_id = request_id
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line, for log aggregators that filter by field."""

    def __init__(self, *, release: str | None = None) -> None:
        # The record's fields are the format: no fmt, datefmt or style.
        super().__init__()
        # The image's APP_RELEASE (settings.LOG_FORMATTERS passes it).
        self.release = release

    @override
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(self.entry(record), default=str)

    def entry(self, record: logging.LogRecord) -> dict[str, object]:
        """The fields of the line: the record's, then whatever `extra=` added."""
        entry: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", request_id_var.get()),
            "process": record.process,
        }
        if self.release:
            entry["release"] = self.release
        task = task_var.get()
        if task is not None:
            entry["task_id"], entry["task_name"] = task
        if record.exc_info:
            entry["exc_info"] = self.formatException(record.exc_info)
        if record.stack_info:
            entry["stack_info"] = self.formatStack(record.stack_info)
        for key, value in record.__dict__.items():
            if key in _STANDARD_ATTRIBUTES or key in entry:
                continue
            if key == "data" and record.name.startswith("celery"):
                # Celery attaches the arguments of the task to its own lines.
                # Arguments never go to the log; the id and the name are above.
                # See docs/settings.md#logging.
                continue
            entry[key] = value
        return entry


# gunicorn's access atoms (docs.gunicorn.org/en/stable/settings.html#access-log-format)
# that become fields of a JSON access line, by field name.
ACCESS_FIELDS: Final = {
    "method": "m",
    "path": "U",
    "query": "q",
    "status": "s",
    "bytes": "B",
    "duration_us": "D",
    "referer": "f",
    "user_agent": "a",
    # The peer is always the Docker gateway: the client is in X-Forwarded-For,
    # the whole chain, including entries a client forged (docs/deploy.md#gunicorn).
    "forwarded_for": "{x-forwarded-for}i",
}


class AccessJsonFormatter(JsonFormatter):
    """gunicorn's access log as JSON: one field per part of the request.

    gunicorn logs each request with its atoms as the record's arguments, after
    Django has answered, so the request id comes from the response header Django
    set (core.middleware.RequestIdMiddleware). gunicorn escapes the double quotes
    of every text atom for its own text format; JSON escapes them itself.
    docker/prod/gunicorn.conf.py installs it when DJANGO_LOG_FORMAT is json.
    """

    @override
    def entry(self, record: logging.LogRecord) -> dict[str, object]:
        entry = super().entry(record)
        atoms = record.args
        if not isinstance(atoms, Mapping):
            return entry
        fields = {name: _unescape(atoms[atom]) for name, atom in ACCESS_FIELDS.items()}
        entry["message"] = f"{fields['method']} {fields['path']} {fields['status']}"
        entry["request_id"] = _unescape(atoms["{x-request-id}o"])
        entry.update(fields)
        return entry


def _unescape(value: object) -> object:
    return value.replace('\\"', '"') if isinstance(value, str) else value
