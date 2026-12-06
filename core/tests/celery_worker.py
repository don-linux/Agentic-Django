"""
A real `celery worker` process on the tests' Valkey, and what to ask of it.

The settings under test (acks_late, the prefetch multiplier, accept_content,
retry_on_worker_lost, ignore_result, the root logger) only act inside a worker:
tests/test_celery_worker.py starts one with the project's own settings, sends it
tasks from core/tests/celery_worker_tasks.py and watches what it does.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from typing import TYPE_CHECKING

from celery import Celery
from redis import Redis

from core.tests.production_settings import BASE_DIR

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from typing import Self

READY_SECONDS = 90
STOP_SECONDS = 30
POLL_SECONDS = 0.1


def wait_until(condition: Callable[[], bool], *, seconds: float, what: str) -> None:
    """Poll `condition`; raise AssertionError naming `what` when it never holds."""
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            message = f"Timed out after {seconds} s waiting for {what}."
            raise AssertionError(message)
        time.sleep(POLL_SECONDS)


def holds_for(condition: Callable[[], bool], *, seconds: float, what: str) -> None:
    """Poll `condition` for `seconds`; raise AssertionError when it stops holding.

    For what a worker must not do: it asks the broker for its next message a moment
    after it starts a task, so one reading right then would miss it.
    """
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if not condition():
            message = f"{what} stopped holding within {seconds} s."
            raise AssertionError(message)
        time.sleep(POLL_SECONDS)


class WorkerProcess:
    """`celery -A config worker` with one prefork process, reading one queue."""

    def __init__(
        self, *, broker_url: str, result_backend: str, queue: str, log: Path
    ) -> None:
        self.broker_url = broker_url
        self.result_backend = result_backend
        self.queue = queue
        self.log = log
        self._process: subprocess.Popen[bytes] | None = None

    def __enter__(self) -> Self:
        env = {**os.environ, "DJANGO_LOG_FORMAT": "json"}
        # --without-*: no gossip, mingle or heartbeat events between workers, which
        # only matter with several workers on one broker.
        command = [
            sys.executable,
            "-m",
            "celery",
            "--app=config",
            f"--broker={self.broker_url}",
            f"--result-backend={self.result_backend}",
            "worker",
            f"--queues={self.queue}",
            "--pool=prefork",
            "--concurrency=1",
            "--without-gossip",
            "--without-mingle",
            "--without-heartbeat",
            "--loglevel=INFO",
            "--include=core.tests.celery_worker_tasks",
        ]
        with self.log.open("wb") as output:
            self._process = subprocess.Popen(
                command,
                cwd=BASE_DIR,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
        # `with` does not call __exit__ when __enter__ raises: stop it here.
        try:
            wait_until(
                self._answers,
                seconds=READY_SECONDS,
                what=(
                    f"the worker to answer a ping; its output:\n{self.output()[-3000:]}"
                ),
            )
        except BaseException:
            self._stop()
            raise
        return self

    def __exit__(self, *exc_info: object) -> None:
        self._stop()

    def _stop(self) -> None:
        assert self._process is not None
        self._process.send_signal(signal.SIGTERM)
        try:
            self._process.wait(timeout=STOP_SECONDS)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()

    def _answers(self) -> bool:
        assert self._process is not None
        assert self._process.poll() is None, self.output()
        # Not by a line of its log: what the logs look like is under test.
        with Celery("probe", broker=self.broker_url) as probe:
            return bool(probe.control.ping(timeout=1))

    def output(self) -> str:
        return self.log.read_text(encoding="utf-8", errors="replace")

    def queued(self) -> int:
        """Messages the broker still holds for the queue: none taken by the worker."""
        # The queue is a Valkey list of the same name (kombu's redis transport).
        with Redis.from_url(self.broker_url) as client:
            return client.llen(self.queue)
