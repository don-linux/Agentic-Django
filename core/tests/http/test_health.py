from __future__ import annotations

import logging
import time
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest
from django.db import OperationalError
from redis.exceptions import ConnectionError as ValkeyConnectionError

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

# Valkey on a closed port: every call to it fails at once, as during an outage.
DEAD_VALKEY = {
    "default": {
        "BACKEND": "core.cache_backend.ValkeyCache",
        "LOCATION": "redis://127.0.0.1:1/15",
        "OPTIONS": {"socket_connect_timeout": 0.05, "socket_timeout": 0.05},
    },
}
# The timeout of the health check in docker/prod/compose.yaml.
PROBE_TIMEOUT_SECONDS = 3


def test_health_ok(client: Client) -> None:
    response = client.get("/health/", HTTP_HOST="127.0.0.1")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"ok\n"
    assert response.headers["Content-Type"].startswith("text/plain")
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("path", ["/health/", "/health/live/"])
def test_health_ignores_disallowed_host(client: Client, path: str) -> None:
    response = client.get(path, HTTP_HOST="not-allowed.example")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"ok\n"


def test_health_skips_ssl_redirect(client: Client, settings: Settings) -> None:
    settings.SECURE_SSL_REDIRECT = True

    health = client.get("/health/")
    other = client.get("/api/v1/")

    assert health.status_code == HTTPStatus.OK
    assert health.content == b"ok\n"
    assert other.status_code == HTTPStatus.MOVED_PERMANENTLY
    assert other["Location"].startswith("https://")


def test_health_database_unavailable(
    client: Client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # An open connection gives a cursor after the server is gone: only a query tells.
    connection = MagicMock()
    connection.cursor().__enter__().execute.side_effect = OperationalError(
        "could not connect to server at postgres_db"
    )
    monkeypatch.setattr("core.middleware.connection", connection)

    with caplog.at_level(logging.WARNING, logger="core.middleware"):
        response = client.get("/health/")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.content == b"database unavailable\n"
    assert response.headers["Cache-Control"] == "no-store"
    assert b"postgres_db" not in response.content
    # The reason goes to the log, with its traceback, not to the client.
    [record] = [r for r in caplog.records if r.name == "core.middleware"]
    assert record.getMessage() == "healthcheck database unavailable"
    assert record.exc_info
    assert record.exc_info[0] is OperationalError


def test_health_is_strict_while_the_cache_fails_open(
    client: Client,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # Ordinary cache calls fail open on this backend; the probe must not, or an
    # outage would never show.
    settings.CACHES = DEAD_VALKEY
    started = time.monotonic()

    with caplog.at_level(logging.WARNING, logger="core.middleware"):
        response = client.get("/health/")

    assert time.monotonic() - started < PROBE_TIMEOUT_SECONDS
    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.content == b"cache unavailable\n"
    assert response.headers["Cache-Control"] == "no-store"
    # The reason goes to the log, with its traceback, not to the client.
    [record] = [r for r in caplog.records if r.name == "core.middleware"]
    assert record.getMessage() == "healthcheck cache unavailable"
    assert record.exc_info
    assert record.exc_info[0] is ValkeyConnectionError


def test_liveness_touches_neither_the_database_nor_the_cache(
    client: Client,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_cursor(*_args: object, **_kwargs: object) -> None:
        message = "could not connect to server at postgres_db"
        raise OperationalError(message)

    settings.CACHES = DEAD_VALKEY
    monkeypatch.setattr("core.middleware.connection.cursor", fail_cursor)

    response = client.get("/health/live/")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"ok\n"
    assert response.headers["Content-Type"].startswith("text/plain")
    assert response.headers["Cache-Control"] == "no-store"


@pytest.mark.django_db
def test_a_script_prefix_does_not_hide_the_probe(
    client: Client, settings: Settings
) -> None:
    settings.FORCE_SCRIPT_NAME = "/svc"

    response = client.get("/health/live/", HTTP_HOST="not-allowed.example")

    assert response.status_code == HTTPStatus.OK


def test_head_answers_each_probe_as_get_does_without_the_body(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_cursor(*_args: object, **_kwargs: object) -> None:
        message = "could not connect to server at postgres_db"
        raise OperationalError(message)

    ready = client.head("/health/")
    live = client.head("/health/live/")
    monkeypatch.setattr("core.middleware.connection.cursor", fail_cursor)
    unavailable = client.head("/health/")

    assert ready.status_code == HTTPStatus.OK
    assert live.status_code == HTTPStatus.OK
    assert unavailable.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    for response in (ready, live, unavailable):
        assert response.content == b""
        assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"


def test_health_rejects_non_get_as_plain_text(client: Client) -> None:
    for response in (client.post("/health/"), client.delete("/health/live/")):
        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
        assert response.headers["Allow"] == "GET, HEAD"
        assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.content == b""
