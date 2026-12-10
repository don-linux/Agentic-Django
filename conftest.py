from __future__ import annotations

import logging
import os
from itertools import pairwise
from typing import TYPE_CHECKING

import pytest
from axes.handlers.proxy import AxesProxyHandler
from django.conf import settings as django_settings
from django.core.cache import caches
from django.core.cache.backends.locmem import LocMemCache
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext

from apps.users.tests.factories import UserFactory
from core import cache_backend
from core.tests.accounts import SECURITY_LOGGER
from core.tests.accounts import token_for
from core.tests.cache_helpers import DEAD_VALKEY
from core.tests.on_commit import unchecked_on_commit_errors

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterator

    from django.test import override_settings
    from pytest_django.fixtures import Settings

    from apps.users.models import User

    ConstantQueriesCheck = Callable[[Callable[[], object], Callable[[], object]], None]
    TrustedProxies = Callable[[int], override_settings]

# Fixture modules: the adapter between framework-neutral tests and Ninja
# (trusted_proxies) and the real-Valkey fixtures.
pytest_plugins = [
    "core.tests.clock",
    "core.tests.ninja.fixtures",
    "core.tests.valkey_fixtures",
]

# Celery reads this variable before the Django setting, so a shell that exports it
# would point the tests at a real broker in spite of config/settings/test.py.
os.environ.pop("CELERY_BROKER_URL", None)

# The test layers of docs/development.md#test-layout, one marker each.
LAYERS = ("http", "ninja")


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Mark each test under a tests/http/ or tests/ninja/ directory with that layer."""
    for item in items:
        parts = item.path.relative_to(config.rootpath).parts
        for parent, child in pairwise(parts):
            if parent == "tests" and child in LAYERS:
                item.add_marker(child)
                break


@pytest.fixture(autouse=True)
def on_commit_errors() -> Iterator[list[logging.LogRecord]]:
    """
    The errors of robust on_commit callbacks; the test fails if any is unchecked.

    See core/tests/on_commit.py.
    """
    with unchecked_on_commit_errors() as records:
        yield records


@pytest.fixture
def throttled_api(settings: Settings) -> None:
    """
    Serve /api/v1/ with the global throttles at anon 100/min and user 2/min.

    See core/tests/throttled_urls.py.
    """
    settings.ROOT_URLCONF = "core.tests.throttled_urls"


@pytest.fixture(autouse=True)
def _media_storage(settings: Settings) -> None:
    # Uploads go to memory: tests never touch the disk.
    settings.STORAGES = {
        **settings.STORAGES,
        "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    }


@pytest.fixture
def clear_caches() -> Callable[[], None]:
    """
    Return a function that empties every configured cache.

    It refuses any backend that is not in memory: on Valkey, clear() is FLUSHDB,
    which would wipe the sessions, rate limits and throttles of a real server.
    """

    def clear() -> None:
        for alias in django_settings.CACHES:
            backend = caches[alias]
            if not isinstance(backend, LocMemCache):
                message = (
                    f"cache {alias!r} is not in memory: tests never clear a server"
                )
                raise TypeError(message)
            backend.clear()

    return clear


@pytest.fixture(autouse=True)
def _clear_cache(clear_caches: Callable[[], None]) -> None:
    clear_caches()


@pytest.fixture(autouse=True)
def _fresh_valkey_breakers(monkeypatch: pytest.MonkeyPatch) -> None:
    # Per process, like the cache: a server one test left failed is not failed
    # for the next one.
    monkeypatch.setattr(cache_backend, "_breakers", {})


@pytest.fixture
def no_email_rate_limits(settings: Settings) -> None:
    """Lift allauth's caps on verification and password reset emails."""
    settings.ACCOUNT_RATE_LIMITS = {
        **settings.ACCOUNT_RATE_LIMITS,
        "confirm_email": None,
        "reset_password": None,
    }


@pytest.fixture
def security_events(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    """caplog, recording the account security events at INFO."""
    caplog.set_level(logging.INFO, logger=SECURITY_LOGGER)
    return caplog


@pytest.fixture
def valkey_outage(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the default cache at a closed port, with sessions in cached_db."""
    settings.CACHES = DEAD_VALKEY
    # The production engine: cached_db, deleting the cached copy first.
    settings.SESSION_ENGINE = "core.session_store"
    # django-axes keeps the cache it was built with: build it again on this one.
    monkeypatch.setattr(AxesProxyHandler, "implementation", None)


@pytest.fixture
def user(db: None) -> User:
    return UserFactory.create()


@pytest.fixture
def user_client(user: User) -> Client:
    """
    A Django test client signed in as `user` the way app clients are.

    The API takes the session cookie from staff only (core.api.auth.cookieAuth),
    so `user` logs in through allauth headless and every request sends its
    X-Session-Token: the authentication, and the queries, of a real client.
    Independent of `client`, which unauthenticated tests use; a staff browser
    session is `admin_client`.
    """
    return Client(headers={"X-Session-Token": token_for(user)})


@pytest.fixture
def assert_constant_queries() -> ConstantQueriesCheck:
    """
    Return a check that fails when a request's query count grows with the data.

    `check(call, grow)` runs `call()`, then `grow()` to add rows, then `call()`
    again, and asserts both runs made the same number of queries (an N+1 guard).
    """

    def check(call: Callable[[], object], grow: Callable[[], object]) -> None:
        with CaptureQueriesContext(connection) as small:
            call()
        grow()
        with CaptureQueriesContext(connection) as large:
            call()
        assert len(small) == len(large), (
            f"query count grew from {len(small)} to {len(large)} when data grew: N+1?"
        )

    return check
