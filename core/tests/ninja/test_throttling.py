"""The API's throttles (core/api/throttling.py) and the guard on their rates."""

import threading
import time
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest
from hypothesis import example
from hypothesis import given
from hypothesis import settings as hypothesis_settings
from hypothesis import strategies as st
from ninja.throttling import SimpleRateThrottle

from config.settings.guards import assert_throttle_rates
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle
from core.tests.ninja.support import client_for
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings
from core.tests.production_settings import load_settings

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


# The alphabet of a rate (docs/api.md#throttling): numbers with and without
# zeros, the slash, Ninja's units and the typos near them. Outside it the guard
# is stricter than int(), which Ninja calls: " 5", "+5" and "5_0" parse there
# and are refused here.
NUMBERS = ("", "0", "00", "1", "05", "60")
UNITS = ("", "s", "sec", "m", "min", "h", "hour", "d", "day")
TYPOS = ("minute", "hours", "hr", "week")
RATES = st.one_of(
    # The shape of a rate, <count>/<window><unit>, zeros and typos included.
    st.tuples(
        st.sampled_from(NUMBERS),
        st.sampled_from(NUMBERS),
        st.sampled_from(UNITS + TYPOS),
    ).map(lambda parts: f"{parts[0]}/{parts[1]}{parts[2]}"),
    # Any string of the same tokens: no slash, two slashes, a unit first.
    st.lists(
        st.sampled_from([*NUMBERS[1:], "/", *UNITS[1:], *TYPOS]), min_size=1, max_size=6
    ).map("".join),
)


def _guard_accepts(rate: str) -> bool:
    try:
        assert_throttle_rates({"user": rate})
    except ImproperlyConfigured:
        return False
    return True


def _ninja_parses_a_positive_rate(rate: str) -> bool:
    # SimpleRateThrottle(rate) parses the rate as AnonRateThrottle("10/s") does
    # in Ninja's guide; a string it cannot parse raises ValueError.
    try:
        throttle = SimpleRateThrottle(rate)
    except ValueError:
        return False
    return all(
        value is not None and value > 0
        for value in (throttle.num_requests, throttle.duration)
    )


# Every run checks the same rates, until Hypothesis is upgraded.
@hypothesis_settings(max_examples=500, deadline=None, derandomize=True, database=None)
@given(RATES)
@example("100/5m")
@example("60/minute")
def test_the_guard_accepts_exactly_the_rates_ninja_parses_above_zero(
    rate: str,
) -> None:
    assert _guard_accepts(rate) == _ninja_parses_a_positive_rate(rate), rate


def test_a_malformed_rate_is_refused_by_its_scope() -> None:
    with pytest.raises(ImproperlyConfigured, match="'user'"):
        assert_throttle_rates({"user": "600 per minute"})


# A zero count and a zero window.
ZERO_RATES = ["0/min", "5/0"]


@pytest.mark.parametrize("rate", ZERO_RATES)
def test_a_zero_rate_or_window_is_refused(rate: str) -> None:
    # Ninja parses "0/min" (every request is a 429) and "5/0" (a zero window).
    with pytest.raises(ImproperlyConfigured, match="above zero"):
        assert_throttle_rates({"anon": rate})


def test_a_malformed_rate_in_the_environment_refuses_to_start() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_settings(
            "config.settings.base",
            "NINJA_DEFAULT_THROTTLE_RATES",
            env={"DJANGO_THROTTLE_USER_RATE": "600 per minute"},
        )

    assert "DJANGO_THROTTLE_USER_RATE" in excinfo.value.stderr
    assert "600 per minute" not in excinfo.value.stderr
