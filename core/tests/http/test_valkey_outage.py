"""A Valkey that hangs costs the API and the readiness probe one wait, not a queue."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest

from config.settings.base import build_valkey_cache
from core.tests.sockets import hanging_tcp_server

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

# Seconds the hung Valkey tests wait per attempt.
HUNG_VALKEY_TIMEOUT = 0.2


def _hung_valkey(port: int) -> dict[str, Any]:
    """The production CACHES entry, pointed at a Valkey that never answers."""
    entry = build_valkey_cache(f"redis://127.0.0.1:{port}/7")
    options = entry["OPTIONS"]
    assert isinstance(options, dict)
    # Shorter than production's second, so the test waits less.
    options["socket_connect_timeout"] = HUNG_VALKEY_TIMEOUT
    options["socket_timeout"] = HUNG_VALKEY_TIMEOUT
    return {"default": entry}


def test_readiness_is_503_after_one_timeout_when_valkey_hangs(
    client: Client, settings: Settings
) -> None:
    with hanging_tcp_server() as server:
        settings.CACHES = _hung_valkey(server.port)
        response = client.get("/health/")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.content == b"cache unavailable\n"
    # One attempt, given up at the socket timeout.
    assert server.connections == 1
    assert server.hung_up_on == 0


def test_the_api_is_served_when_valkey_hangs_after_a_single_wait(
    user_client: Client,
    settings: Settings,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with (
        hanging_tcp_server() as server,
        caplog.at_level(logging.WARNING, logger="core.cache"),
    ):
        settings.CACHES = _hung_valkey(server.port)
        response = user_client.get("/api/v1/users/me/")

    assert response.status_code == HTTPStatus.OK
    # However many cache calls the request makes, only the first waits; the others
    # fail at once without a connection (core.cache_backend.Breaker).
    assert [r.name for r in caplog.records] == ["core.cache"]
    assert server.connections == 1
    assert server.hung_up_on == 0
