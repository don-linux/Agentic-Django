from __future__ import annotations

import logging
import time
from datetime import timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest import mock

import pytest
from django.contrib.auth import SESSION_KEY
from django.contrib.sessions.backends.base import VALID_KEY_CHARS
from django.contrib.sessions.models import Session
from django.core.cache.backends.redis import RedisCache
from django.core.exceptions import ImproperlyConfigured
from django.test import Client
from django.utils import timezone
from redis.exceptions import ConnectionError as ValkeyConnectionError
from redis.exceptions import ResponseError
from redis.exceptions import TimeoutError as ValkeyTimeoutError

from core import cache_backend
from core.cache_backend import WARNING_INTERVAL
from core.cache_backend import OutageLog
from core.cache_backend import ValkeyCache
from core.session_store import SessionStore
from core.tests.cache_helpers import DEAD_OPTIONS
from core.tests.cache_helpers import MAX_TTL
from core.tests.cache_helpers import ONE_MINUTE
from core.tests.cache_helpers import SESSION_URL
from core.tests.cache_helpers import closed_port_backend
from core.tests.cache_helpers import outage_session_token

if TYPE_CHECKING:
    from pytest_django import DjangoAssertNumQueries
    from pytest_django.fixtures import Settings

DEFAULT_TTL = 300
ME_URL = "/api/v1/users/me/"


@pytest.fixture(autouse=True)
def _silent_outage_log(monkeypatch: pytest.MonkeyPatch) -> None:
    # The log is rate limited per process: every test starts with a fresh one.
    monkeypatch.setattr(cache_backend, "outage_log", OutageLog(WARNING_INTERVAL))


@pytest.fixture
def dead() -> ValkeyCache:
    """A backend whose server is a closed port."""
    return closed_port_backend(OPTIONS=DEAD_OPTIONS)


def test_a_key_without_timeout_gets_max_ttl() -> None:
    backend = closed_port_backend(TIMEOUT=DEFAULT_TTL, MAX_TTL=MAX_TTL)

    assert backend.get_backend_timeout(None) == MAX_TTL


@pytest.mark.parametrize("max_ttl", [None, True, [3600]])
def test_max_ttl_must_be_a_number_of_seconds(max_ttl: object) -> None:
    with pytest.raises(ImproperlyConfigured, match="MAX_TTL"):
        closed_port_backend(MAX_TTL=max_ttl)


def test_explicit_and_default_timeouts_are_kept() -> None:
    backend = closed_port_backend(TIMEOUT=DEFAULT_TTL, MAX_TTL=MAX_TTL)

    assert backend.get_backend_timeout() == DEFAULT_TTL
    assert backend.get_backend_timeout(ONE_MINUTE) == ONE_MINUTE
    # MAX_TTL only stands in for a missing timeout: a longer one is kept.
    assert backend.get_backend_timeout(2 * MAX_TTL) == 2 * MAX_TTL
    # Zero or less still means "expire now", as in Django's backend.
    assert backend.get_backend_timeout(0) == 0
    assert backend.get_backend_timeout(-ONE_MINUTE) == 0


def test_reads_fail_open_as_on_an_empty_cache(dead: ValkeyCache) -> None:
    assert dead.get("key") is None
    assert dead.get("key", "fallback") == "fallback"
    assert dead.get_many(["one", "two"]) == {}
    assert dead.has_key("key") is False
    assert "key" not in dead
    assert dead.get_or_set("key", "computed") == "computed"


def test_writes_fail_open_without_raising(dead: ValkeyCache) -> None:
    dead.set("key", "value")

    # add() succeeds as on an empty cache; set_many() names what was not stored.
    assert dead.add("key", "value") is True
    assert dead.touch("key") is False
    assert dead.set_many({"one": 1, "two": 2}) == ["one", "two"]


def test_counters_find_no_key(dead: ValkeyCache) -> None:
    with pytest.raises(ValueError, match="not found"):
        dead.incr("key")


def test_a_timeout_fails_open_and_other_errors_still_raise() -> None:
    backend = closed_port_backend()
    # Django's RedisCache.get, which ValkeyCache.get wraps, raises what the
    # server answered.
    timeout = ValkeyTimeoutError("Timeout reading from socket")

    with mock.patch.object(RedisCache, "get", side_effect=timeout):
        assert backend.get("key", "fallback") == "fallback"

    with (
        mock.patch.object(RedisCache, "get", side_effect=ResponseError("WRONGTYPE")),
        pytest.raises(ResponseError),
    ):
        backend.get("key")


def test_an_outage_is_logged_once_per_interval(
    dead: ValkeyCache,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    now = [0.0]
    monkeypatch.setattr(
        cache_backend,
        "outage_log",
        OutageLog(WARNING_INTERVAL, clock=lambda: now[0]),
    )

    with caplog.at_level(logging.WARNING, logger="core.cache"):
        dead.get("key")
        dead.set("key", "value")
        dead.has_key("key")
        first_burst = len(caplog.records)
        now[0] += WARNING_INTERVAL
        dead.get("key")

    assert first_burst == 1
    assert [record.name for record in caplog.records] == ["core.cache"] * 2
    message = caplog.records[0].getMessage()
    assert "cache get failed open" in message
    assert "ConnectionError" in message
    # The error's own text says which server did not answer.
    assert "127.0.0.1:1" in message


def test_deletes_raise_while_valkey_is_down(dead: ValkeyCache) -> None:
    # A value or a session that could not be removed must not look removed.
    key = "users.user:v1:42"

    with pytest.raises(ValkeyConnectionError):
        dead.delete(key)


def test_rate_limit_bookkeeping_deletes_fail_open(
    dead: ValkeyCache,
) -> None:
    # allauth and django-axes delete these keys on every login.
    key = "allauth:rl:allauth.account:login:30/60/ip:ip:127.0.0.1:lock"

    assert dead.delete(key) is False


def test_ping_never_fails_open(dead: ValkeyCache) -> None:
    with pytest.raises(ValkeyConnectionError):
        dead.ping()


@pytest.mark.django_db
def test_a_throttled_request_is_served_during_an_outage(
    user_client: Client,
    caplog: pytest.LogCaptureFixture,
    request: pytest.FixtureRequest,
) -> None:
    # user_client logs in with a saved session: start the outage after it.
    request.getfixturevalue("valkey_outage")
    # An authenticated request: Ninja runs its throttles after the permissions.
    with caplog.at_level(logging.WARNING, logger="core.cache"):
        response = user_client.get(ME_URL)

    assert response.status_code == HTTPStatus.OK
    assert [record.name for record in caplog.records] == ["core.cache"]


@pytest.mark.django_db
@pytest.mark.usefixtures("valkey_outage")
def test_login_and_the_session_work_during_an_outage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def no_sleep(_seconds: float) -> None:
        message = "allauth waited for its rate-limit lock: add() did not fail open"
        raise AssertionError(message)

    # allauth sleeps (time.sleep) between attempts to take its lock, then
    # answers 429.
    monkeypatch.setattr(time, "sleep", no_sleep)

    token = outage_session_token()
    me = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    assert me.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_a_logout_that_fails_during_an_outage_changes_nothing(
    settings: Settings, request: pytest.FixtureRequest
) -> None:
    # Signed in while Valkey answers: the session has its cached copy.
    token = outage_session_token()
    in_service = settings.CACHES
    request.getfixturevalue("valkey_outage")

    # The cached copy cannot be removed, so the logout must not look done: the
    # request fails (a 500 in production) and the client retries.
    with pytest.raises(ValkeyConnectionError):
        Client().delete(SESSION_URL, HTTP_X_SESSION_TOKEN=token)
    during = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)
    settings.CACHES = in_service
    after = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    # Not half done either: the row and the cached copy still agree.
    assert during.status_code == HTTPStatus.OK
    assert after.status_code == HTTPStatus.OK
    assert SESSION_KEY in Session.objects.get(session_key=token).get_decoded()


@pytest.mark.django_db
def test_a_session_whose_cached_copy_cannot_be_deleted_keeps_its_row(
    request: pytest.FixtureRequest,
) -> None:
    # How the session list and a deactivation end a session: by its key.
    token = outage_session_token()
    request.getfixturevalue("valkey_outage")

    with pytest.raises(ValkeyConnectionError):
        SessionStore(token).delete()

    assert Session.objects.filter(session_key=token).exists()


SESSION_KEY_COLUMN_LENGTH = 40


@pytest.mark.django_db
def test_a_key_as_long_as_the_session_column_still_opens_its_session() -> None:
    # django_session.session_key holds 40 characters, here every one Django
    # draws keys from; only a longer key or another character is one Django
    # could not have made (test_a_token_django_could_not_have_made_is_401).
    key = VALID_KEY_CHARS.ljust(SESSION_KEY_COLUMN_LENGTH, "a")
    Session.objects.create(
        session_key=key,
        session_data=SessionStore().encode({"kept": True}),
        expire_date=timezone.now() + timedelta(minutes=1),
    )

    assert SessionStore().exists(key)
    assert SessionStore(key).load() == {"kept": True}


@pytest.mark.django_db
def test_a_cached_session_opens_without_the_database(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    # The row is read, and checked again, only when the copy is missing.
    store = SessionStore()
    store["kept"] = True
    store.save()

    with django_assert_num_queries(0):
        assert SessionStore(store.session_key).load() == {"kept": True}
