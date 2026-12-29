from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING
from unittest import mock

import pytest
from celery import shared_task
from django.db import transaction

from config import celery_app
from core.tasks import enqueue_on_commit
from core.tasks import ping
from core.tests.sockets import hanging_tcp_server

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterator

    from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

pytestmark = pytest.mark.django_db

# The real-broker tests: each publish attempt gives up after one socket
# timeout, so a broker outage does not hold the request that enqueues.
SOCKET_TIMEOUT = 0.2
ENQUEUE_ANSWER_SECONDS = 2
# Celery's default: the first and three retries.
PUBLISH_ATTEMPTS = 4


@shared_task(name="core.tests.notify")
def _notify(*, email: str) -> None:
    """A task with an argument that no log line may show."""


@pytest.fixture
def apply_async() -> Iterator[mock.Mock]:
    """Replace the publish of `ping`, so tests can see how it is called."""
    with mock.patch.object(ping, "apply_async") as patched:
        yield patched


def test_ping_answers_pong() -> None:
    assert ping.apply().get() == "pong"


def test_a_task_is_published_once_after_the_commit(
    apply_async: mock.Mock,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        enqueue_on_commit(ping, report_id=7)
        # Still inside the transaction: nothing has been sent.
        apply_async.assert_not_called()

    apply_async.assert_called_once_with(kwargs={"report_id": 7})


def test_arguments_must_be_plain_json_values(
    apply_async: mock.Mock,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    # Checked when the service enqueues, not when the broker is reached: the tests
    # send no task, so nothing else would tell.
    with (
        django_capture_on_commit_callbacks(execute=True) as callbacks,
        pytest.raises(TypeError, match="JSON serializer"),
    ):
        enqueue_on_commit(ping, user=object())

    assert callbacks == []
    apply_async.assert_not_called()


def test_a_failed_publish_is_logged_and_the_other_callbacks_still_run(
    apply_async: mock.Mock,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    on_commit_errors: list[logging.LogRecord],
) -> None:
    apply_async.side_effect = ValueError("not a broker error")
    ran: list[str] = []

    with django_capture_on_commit_callbacks(execute=True):
        enqueue_on_commit(ping)
        transaction.on_commit(lambda: ran.append("next"))

    assert ran == ["next"]
    assert len(on_commit_errors) == 1
    assert on_commit_errors[0].exc_info
    assert str(on_commit_errors[0].exc_info[1]) == "not a broker error"
    on_commit_errors.clear()


@pytest.fixture
def real_broker() -> Iterator[Callable[[str], None]]:
    """Publish for real, to the broker URL the test gives; restore the app after."""
    conf = celery_app.conf
    saved = {
        "broker_url": conf.broker_url,
        "broker_transport_options": conf.broker_transport_options,
    }

    def point_at(url: str) -> None:
        conf["broker_url"] = url
        conf.broker_transport_options = {
            "socket_connect_timeout": SOCKET_TIMEOUT,
            "socket_timeout": SOCKET_TIMEOUT,
            "socket_keepalive": True,
        }

    # Celery keeps its broker pools from the first publish: the test gets fresh
    # ones for its broker, and the suite gets its own back afterwards.
    with (
        mock.patch.object(celery_app, "_pool", None),
        mock.patch.object(celery_app.amqp, "_producer_pool", None),
    ):
        try:
            yield point_at
        finally:
            for name, value in saved.items():
                setattr(conf, name, value)


def _enqueue_errors(
    caplog: pytest.LogCaptureFixture,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> tuple[list[tuple[str, str]], float]:
    started = time.monotonic()
    with (
        caplog.at_level(logging.ERROR),
        django_capture_on_commit_callbacks(execute=True),
    ):
        enqueue_on_commit(_notify, email="private-value")
    elapsed = time.monotonic() - started
    errors = [
        (record.name, record.getMessage())
        for record in caplog.records
        if record.levelno == logging.ERROR
    ]
    return errors, elapsed


def test_enqueue_on_commit_survives_a_closed_broker(
    real_broker: Callable[[str], None],
    caplog: pytest.LogCaptureFixture,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    real_broker("redis://127.0.0.1:6390/7")

    errors, elapsed = _enqueue_errors(caplog, django_capture_on_commit_callbacks)

    assert errors == [("core.tasks", "could not enqueue task core.tests.notify")]
    assert elapsed < ENQUEUE_ANSWER_SECONDS
    # The arguments of a task never reach the log.
    assert "private-value" not in caplog.text


def test_enqueue_on_commit_is_bounded_when_the_broker_hangs(
    real_broker: Callable[[str], None],
    caplog: pytest.LogCaptureFixture,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    with hanging_tcp_server() as server:
        real_broker(f"redis://127.0.0.1:{server.port}/7")

        errors, _ = _enqueue_errors(caplog, django_capture_on_commit_callbacks)

    assert errors == [("core.tasks", "could not enqueue task core.tests.notify")]
    # Bounded however busy the machine: each attempt is given up by the client at its
    # socket timeout rather than by the server.
    assert 1 <= server.connections <= PUBLISH_ATTEMPTS
    assert server.hung_up_on == 0
