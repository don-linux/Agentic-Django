"""Two workers share one throttle counter on a real Valkey (marker valkey)."""

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpRequest
from ninja.throttling import SimpleRateThrottle
from ninja.throttling import UserRateThrottle

from core.tests.ninja.support import client_for

if TYPE_CHECKING:
    from collections.abc import Callable

    from apps.users.models import User
    from core.cache_backend import ValkeyCache

pytestmark = [pytest.mark.valkey, pytest.mark.django_db]


def test_two_workers_share_one_throttle_counter(
    valkey: ValkeyCache,
    second_worker: Callable[[], ValkeyCache],
    monkeypatch: pytest.MonkeyPatch,
    user: User,
) -> None:
    monkeypatch.setattr(SimpleRateThrottle, "THROTTLE_RATES", {"user": "2/min"})
    workers = [valkey, second_worker()]

    class SharedUserThrottle(UserRateThrottle):
        def __init__(self, cache: ValkeyCache) -> None:
            super().__init__()
            self.cache = cache

    def ok(request: HttpRequest) -> dict[str, bool]:
        return {"ok": True}

    statuses = [
        client_for(ok, throttle=[SharedUserThrottle(workers[attempt % 2])])
        .get("/", user=user)
        .status_code
        for attempt in range(3)
    ]

    assert statuses == [HTTPStatus.OK, HTTPStatus.OK, HTTPStatus.TOO_MANY_REQUESTS]
