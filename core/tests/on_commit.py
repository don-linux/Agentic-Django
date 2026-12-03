"""
Fail a test whose robust on_commit callback raised and that never looked.

core.tasks, core.cache and core.files register their callbacks with
robust=True: Django logs a failure and runs the other callbacks, so the test
would pass. conftest.py wraps every test in unchecked_on_commit_errors(); a test
that expects such an error asserts on the records and empties the list.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import TYPE_CHECKING
from typing import override

import pytest

if TYPE_CHECKING:
    from collections.abc import Generator

# Where Django logs a failed robust callback: on a real commit
# (django/db/backends/base/base.py) and under captureOnCommitCallbacks(execute=True)
# (django/test/testcases.py).
ON_COMMIT_LOGGERS = ("django.db.backends.base", "django.test")
# The start of both messages: "Error calling <callback> in on_commit() ...".
ON_COMMIT_ERROR = "Error calling "


class _OnCommitErrors(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.ERROR)
        self.records: list[logging.LogRecord] = []

    @override
    def emit(self, record: logging.LogRecord) -> None:
        if str(record.msg).startswith(ON_COMMIT_ERROR):
            self.records.append(record)


@contextmanager
def unchecked_on_commit_errors() -> Generator[list[logging.LogRecord]]:
    """Yield the failed robust callbacks' records; fail if any is left at the end."""
    handler = _OnCommitErrors()
    loggers = [logging.getLogger(name) for name in ON_COMMIT_LOGGERS]
    for logger in loggers:
        logger.addHandler(handler)
    try:
        yield handler.records
    finally:
        for logger in loggers:
            logger.removeHandler(handler)
    if handler.records:
        messages = [record.getMessage() for record in handler.records]
        pytest.fail(
            "An on_commit callback raised and the test did not check it: "
            f"{messages}. Assert on the on_commit_errors fixture and clear it."
        )
