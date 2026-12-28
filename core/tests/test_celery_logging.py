"""
A worker logs like the web process, with the task and request ids on each line.

See docs/tasks.md#the-worker-in-production.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest
from celery import shared_task
from celery.signals import before_task_publish

from core.logging import REQUEST_ID_HEADER
from core.logging import JsonFormatter
from core.logging import bind_task
from core.logging import task_var
from core.logging import unbind_task
from core.middleware import NO_REQUEST_ID
from core.middleware import request_id_var
from core.tests.production_settings import load_settings

TASK_NAME = "core.tests.log_context"
# Any extra of the line other than `data`.
ROWS = 3


@shared_task(name=TASK_NAME)
def _log_context() -> dict[str, Any]:
    """Return what a log line written inside this task would carry."""
    return {"request_id": request_id_var.get(), "task": task_var.get()}


def _record(name: str = "apps.reports.services", **extra: object) -> logging.LogRecord:
    record = logging.LogRecord(name, logging.INFO, __file__, 1, "report done", (), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_a_task_logs_with_the_request_id_of_its_caller() -> None:
    result = _log_context.apply(headers={REQUEST_ID_HEADER: "req-42"})

    assert result.get() == {"request_id": "req-42", "task": (result.id, TASK_NAME)}
    assert request_id_var.get() == NO_REQUEST_ID
    assert task_var.get() is None


def test_without_a_request_the_task_id_stands_in() -> None:
    # A periodic task, or one enqueued by another task: its lines still share an id.
    result = _log_context.apply()

    assert result.get()["request_id"] == result.id


def test_a_published_task_carries_the_request_id() -> None:
    # Celery sends this signal for every message, however it is published.
    headers: dict[str, object] = {}
    token = request_id_var.set("req-77")
    try:
        before_task_publish.send(sender=TASK_NAME, headers=headers)
    finally:
        request_id_var.reset(token)

    assert headers == {REQUEST_ID_HEADER: "req-77"}


def test_unbinding_a_task_that_was_never_bound_changes_nothing() -> None:
    unbind_task(task_id="never-bound")

    assert request_id_var.get() == "-"
    assert task_var.get() is None


def test_a_json_line_written_inside_a_task_names_the_task() -> None:
    bind_task(task_id="task-1", task_name="reports.generate", request_id="req-1")
    try:
        line = json.loads(JsonFormatter().format(_record()))
    finally:
        unbind_task(task_id="task-1")

    assert line["task_id"] == "task-1"
    assert line["task_name"] == "reports.generate"
    assert line["request_id"] == "req-1"


def test_the_arguments_celery_attaches_to_its_lines_never_reach_the_log() -> None:
    # celery.app.trace logs "Task ... succeeded" with extra={"data": {...}}, and
    # that dict holds the task's arguments.
    record = _record(
        "celery.app.trace",
        data={"id": "task-1", "name": "reports.generate", "kwargs": "{'code': 'X1'}"},
        rows=ROWS,
    )

    formatted = JsonFormatter().format(record)
    line = json.loads(formatted)

    assert "data" not in line
    assert "X1" not in formatted
    # Only `data` goes: the other extras of the line stay.
    assert line["rows"] == ROWS


@pytest.mark.parametrize(
    "module",
    ["config.settings.base", "config.settings.local", "config.settings.production"],
)
def test_celery_loggers_write_through_the_console_handler(module: str) -> None:
    # Celery gives celery.task a plain-text handler of its own when it has none. No
    # level: the worker's --loglevel sets it.
    loggers = load_settings(module, "LOGGING")["LOGGING"]["loggers"]

    for name in ("celery", "celery.task"):
        assert loggers[name] == {
            "handlers": ["console"],
            "propagate": False,
        }
