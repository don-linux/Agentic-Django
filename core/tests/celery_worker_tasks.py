"""
The tasks the real-worker tests (core/tests/test_celery_worker.py) send.

The worker imports this module with `celery worker -I`. Each task reports what it
did in a file the test passes in, because the worker is another process.
"""

from __future__ import annotations

import logging
import os
import signal
import time
from pathlib import Path

from celery import shared_task

logger = logging.getLogger(__name__)
POLL_SECONDS = 0.05
GIVE_UP_SECONDS = 60


def _append(path: str, line: str) -> None:
    with Path(path).open("a", encoding="utf-8") as report:
        report.write(f"{line}\n")


@shared_task(name="core.tests.worker.record")
def record(path: str, label: str) -> None:
    """Write `label` to `path` and log it, as any task of the project would."""
    logger.info("recorded %s", label)
    _append(path, label)


@shared_task(name="core.tests.worker.hold")
def hold(path: str, release: str) -> None:
    """Report that it started, then run until the file `release` exists."""
    _append(path, "started")
    deadline = time.monotonic() + GIVE_UP_SECONDS
    while not Path(release).exists() and time.monotonic() < deadline:
        time.sleep(POLL_SECONDS)


@shared_task(name="core.tests.worker.crash", max_retries=1, default_retry_delay=0)
def crash(path: str) -> None:
    """Report a run, then die as the out-of-memory killer would end the process."""
    _append(path, "run")
    os.kill(os.getpid(), signal.SIGKILL)
