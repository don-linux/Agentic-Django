"""
What a real worker does with the project's Celery settings.

Marker `valkey`: each module starts one `celery worker` on the tests' Valkey (the
broker database of core/tests/test_valkey_integration.py) with the settings these
tests run under, and sends it tasks. See docs/tasks.md#the-worker-in-production.
"""

from __future__ import annotations

import json
import uuid
from typing import TYPE_CHECKING

import pytest
from celery import Celery
from celery.result import AsyncResult

from config.settings.base import valkey_url
from core.logging import REQUEST_ID_HEADER
from core.tests.celery_worker import WorkerProcess
from core.tests.celery_worker import holds_for
from core.tests.celery_worker import wait_until

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

pytestmark = pytest.mark.valkey

# Never 1 (the broker) of a server that may be in use, nor the cache's database.
BROKER_DB = 14
SECONDS = 60
RECORD = "core.tests.worker.record"
HOLD = "core.tests.worker.hold"
CRASH = "core.tests.worker.crash"
HELD = 3
SETTLE_SECONDS = 2


@pytest.fixture(scope="module")
def broker_url(server_url: str) -> str:
    return valkey_url(server_url, BROKER_DB)


@pytest.fixture(scope="module")
def worker(
    broker_url: str, run_prefix: str, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[WorkerProcess]:
    log = tmp_path_factory.mktemp("worker") / "worker.log"
    with WorkerProcess(
        broker_url=broker_url,
        result_backend=broker_url,
        queue=f"worker-{run_prefix}",
        log=log,
    ) as running:
        yield running


@pytest.fixture
def lone_worker(
    broker_url: str, run_prefix: str, tmp_path: Path
) -> Iterator[WorkerProcess]:
    """A worker of this test alone: the one test that kills its process needs it."""
    with WorkerProcess(
        broker_url=broker_url,
        result_backend=broker_url,
        queue=f"lone-{run_prefix}-{uuid.uuid4().hex[:8]}",
        log=tmp_path / "worker.log",
    ) as running:
        yield running


def send(
    worker: WorkerProcess,
    name: str,
    *,
    serializer: str = "json",
    headers: dict[str, str] | None = None,
    **kwargs: object,
) -> str:
    """Send a task to the worker's queue, as another process would; return its id."""
    # Not the project's app: its test settings use a broker in memory.
    with Celery("publisher", broker=worker.broker_url) as publisher:
        return publisher.send_task(
            name,
            kwargs=kwargs,
            queue=worker.queue,
            serializer=serializer,
            headers=headers,
        ).id


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def test_a_worker_refuses_a_task_sent_as_pickle(
    worker: WorkerProcess, tmp_path: Path
) -> None:
    report = tmp_path / "report"
    send(worker, RECORD, path=str(report), label="pickle", serializer="pickle")
    send(worker, RECORD, path=str(report), label="json")

    wait_until(lambda: "json" in _lines(report), seconds=SECONDS, what="the json task")

    # One process takes the messages in order: the pickle one came first.
    assert _lines(report) == ["json"]


def test_a_busy_worker_takes_no_more_messages_than_it_runs(
    worker: WorkerProcess, tmp_path: Path
) -> None:
    report, release = tmp_path / "report", tmp_path / "release"
    for _ in range(HELD):
        send(worker, HOLD, path=str(report), release=str(release))
    wait_until(lambda: _lines(report) == ["started"], seconds=SECONDS, what="a task")

    try:
        # One runs; the others wait in the broker, where another worker could take
        # them (CELERY_WORKER_PREFETCH_MULTIPLIER = 1), and the one that runs is not
        # acknowledged yet (CELERY_TASK_ACKS_LATE): a worker that acknowledges on
        # receipt would take the next message right after.
        holds_for(
            lambda: worker.queued() == HELD - 1,
            seconds=SETTLE_SECONDS,
            what="the waiting messages in the broker",
        )
    finally:
        release.touch()
    wait_until(
        lambda: _lines(report) == ["started"] * HELD,
        seconds=SECONDS,
        what="every task to run",
    )


def test_a_task_whose_process_is_killed_is_sent_again_up_to_max_retries(
    lone_worker: WorkerProcess, tmp_path: Path
) -> None:
    report = tmp_path / "report"
    send(lone_worker, CRASH, path=str(report))

    # max_retries=1: the first run, and one more.
    wait_until(
        lambda: _lines(report) == ["run", "run"], seconds=SECONDS, what="the retry"
    )


def test_a_task_leaves_no_result_behind(
    worker: WorkerProcess, tmp_path: Path, broker_url: str
) -> None:
    report = tmp_path / "report"
    task_id = send(worker, RECORD, path=str(report), label="done")
    wait_until(lambda: _lines(report) == ["done"], seconds=SECONDS, what="the task")

    reader = Celery(broker=broker_url, backend=broker_url)
    result: AsyncResult[object] = AsyncResult(task_id, app=reader)
    try:
        # The worker would store SUCCESS if the task did not ignore its result.
        assert result.state == "PENDING"
    finally:
        result.forget()


def test_the_worker_logs_json_like_the_web_process(
    worker: WorkerProcess, tmp_path: Path
) -> None:
    report = tmp_path / "report"
    send(
        worker,
        RECORD,
        path=str(report),
        label=uuid.uuid4().hex,
        headers={REQUEST_ID_HEADER: "req-worker"},
    )
    wait_until(lambda: _lines(report) != [], seconds=SECONDS, what="the task")
    (label,) = _lines(report)
    wait_until(
        lambda: f"recorded {label}" in worker.output(),
        seconds=SECONDS,
        what="the task's log line",
    )

    lines = [line for line in worker.output().splitlines() if line.startswith("{")]
    entries = [json.loads(line) for line in lines]
    # A line of the project's logger, and one of Celery's own: both through the
    # handler of Django's LOGGING, not the plain-text one Celery installs.
    [line] = [entry for entry in entries if entry["message"] == f"recorded {label}"]
    assert line == line | {
        "logger": "core.tests.celery_worker_tasks",
        "request_id": "req-worker",
        "task_name": RECORD,
    }
    assert any(
        entry["message"].endswith(" ready.") and entry["logger"] == "celery.apps.worker"
        for entry in entries
    )
