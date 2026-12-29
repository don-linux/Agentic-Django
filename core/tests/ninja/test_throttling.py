"""The API's throttles (core/api/throttling.py) and their settings."""

import threading
import time
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest

from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle
from core.tests.ninja.support import client_for
from core.tests.production_settings import load_production_settings

if TYPE_CHECKING:
    from django.test import RequestFactory

    from apps.users.models import User
    from conftest import TrustedProxies


def _ok(request: HttpRequest) -> dict[str, bool]:
    return {"ok": True}


def test_the_limit_is_429_with_retry_after() -> None:
    client = client_for(_ok, throttle=[AnonThrottle("1/min")])

    allowed = client.get("/")
    refused = client.get("/")

    assert allowed.status_code == HTTPStatus.OK
    assert refused.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert refused.json() == {"code": "throttled", "detail": "Too many requests."}
    assert int(refused["Retry-After"]) > 0


class _CheckoutThrottle(UserThrottle):
    scope = "orders.checkout"


@pytest.mark.django_db
def test_a_subclass_with_a_scope_counts_apart(user: User) -> None:
    # The recipe of docs/api.md#throttling.
    own = client_for(_ok, throttle=[UserThrottle("9/min"), _CheckoutThrottle("1/min")])
    shared = client_for(_ok, throttle=[UserThrottle("9/min")])

    assert own.get("/", user=user).status_code == HTTPStatus.OK
    assert own.get("/", user=user).status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert shared.get("/", user=user).status_code == HTTPStatus.OK


def test_threads_do_not_share_the_state_of_a_check(rf: RequestFactory) -> None:
    # Ninja's own throttle fails this: wait() reads the last check of any thread
    # (https://github.com/vitalik/django-ninja/pull/1857).
    throttle = AnonThrottle("1/min")
    limited = rf.get("/", REMOTE_ADDR="198.51.100.1")
    fresh = rf.get("/", REMOTE_ADDR="198.51.100.2")
    key = throttle.get_cache_key(limited)
    assert key is not None
    throttle.cache.set(key, [time.time() - 50], 60)
    both_checked = threading.Barrier(2, timeout=5)
    waits: dict[str, float | None] = {}

    def check(name: str, request: HttpRequest) -> None:
        throttle.allow_request(request)
        both_checked.wait()
        waits[name] = throttle.wait()

    threads = [
        threading.Thread(target=check, args=("limited", limited)),
        threading.Thread(target=check, args=("fresh", fresh)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert waits == {"limited": pytest.approx(10, abs=5), "fresh": pytest.approx(60)}


@pytest.mark.parametrize("throttle_class", [AnonThrottle, UserThrottle])
def test_another_threads_check_does_not_let_a_limited_client_through(
    throttle_class: type[AnonThrottle | UserThrottle],
    rf: RequestFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    throttle = throttle_class("2/min")
    limited = rf.get("/", REMOTE_ADDR="198.51.100.1")
    fresh = rf.get("/", REMOTE_ADDR="198.51.100.2")
    limited.user = fresh.user = AnonymousUser()
    assert throttle.allow_request(limited)
    assert throttle.allow_request(limited)

    def another_thread_checks_first() -> float:
        # Ninja reads the clock between reading a history and counting it.
        monkeypatch.setattr(throttle, "timer", time.time)
        other = threading.Thread(target=throttle.allow_request, args=(fresh,))
        other.start()
        other.join()
        return time.time()

    monkeypatch.setattr(throttle, "timer", another_thread_checks_first)

    assert not throttle.allow_request(limited)


def test_a_forged_forwarded_header_does_not_change_the_client(
    trusted_proxies: TrustedProxies,
) -> None:
    client = client_for(_ok, throttle=[AnonThrottle("1/min")])

    def get(forwarded_for: str) -> int:
        meta = {"REMOTE_ADDR": "10.0.0.1", "HTTP_X_FORWARDED_FOR": forwarded_for}
        return client.get("/", META=meta).status_code

    with trusted_proxies(1):
        assert get("1.2.3.4, 203.0.113.7") == HTTPStatus.OK
        assert get("9.9.9.9, 203.0.113.7") == HTTPStatus.TOO_MANY_REQUESTS
        assert get("203.0.113.8") == HTTPStatus.OK


@pytest.mark.parametrize(
    ("env", "expected"), [({}, 1), ({"DJANGO_TRUSTED_PROXY_COUNT": "2"}, 2)]
)
def test_production_shares_one_proxy_count(env: dict[str, str], expected: int) -> None:
    names = ("TRUSTED_PROXY_COUNT", "ALLAUTH_TRUSTED_PROXY_COUNT", "NINJA_NUM_PROXIES")

    production = load_production_settings(*names, env=env)

    assert [production[name] for name in names] == [expected] * 3
