"""
The Valkey cache backend: a TTL on every key, and a policy for outages.

See docs/security.md#valkey-outages.
"""

from __future__ import annotations

import logging
import threading
import time
from functools import partial
from typing import TYPE_CHECKING
from typing import override

from django.core.cache import DEFAULT_CACHE_ALIAS
from django.core.cache import caches
from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.redis import RedisCache
from django.core.exceptions import ImproperlyConfigured
from redis.exceptions import ConnectionError as ValkeyConnectionError
from redis.exceptions import TimeoutError as ValkeyTimeoutError

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Iterable

# One logger name, core.cache, for everything the cache layer reports.
logger = logging.getLogger("core.cache")

# Used when the CACHES entry has no MAX_TTL: 30 days, in seconds.
DEFAULT_MAX_TTL = 2_592_000
# Unreachable, timed out, or refusing the password (a ConnectionError subclass).
OUTAGE_ERRORS = (ValkeyConnectionError, ValkeyTimeoutError)
# Seconds between two outage warnings of one process: every request fails several
# cache calls during an outage, and one line per call would flood the log.
WARNING_INTERVAL = 30.0
# allauth and django-axes delete these rate-limit keys on every login: those
# deletes fail open, or each login would be a 500 during an outage.
# See docs/security.md#valkey-outages.
FAIL_OPEN_DELETE_PREFIXES = ("allauth:rl:", "axes-")
# Seconds a process stops calling a Valkey server after a call to it failed.
# Each call otherwise waits out its own timeout again (and the DNS lookup of a
# stopped container: seconds per call), so one request makes several waits and
# a few requests hold every gunicorn thread. See docs/security.md#valkey-outages.
RETRY_AFTER = 5.0
# The key `ping()` touches. Nothing writes it, and EXPIRE on a missing key
# changes nothing. See docs/ARCHITECTURE.md#deployment.
PING_KEY = "health:ping"
# The key probe() reads when the default cache is not Valkey (the test cache).
PROBE_KEY = "health:probe"


class OutageLog:
    """Log a Valkey outage at most once every `interval` seconds per process."""

    def __init__(
        self,
        interval: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.interval = interval
        self._clock = clock
        self._lock = threading.Lock()
        self._last = float("-inf")

    def warn(self, operation: str, error: Exception) -> None:
        now = self._clock()
        with self._lock:
            if now - self._last < self.interval:
                return
            self._last = now
        # The error text names the host and port, never the password.
        logger.warning(
            "Valkey is unreachable: cache %s failed open (%s: %s). Throttles and "
            "rate limits are not enforced until it is back.",
            operation,
            type(error).__name__,
            error,
        )


outage_log = OutageLog(WARNING_INTERVAL)


class Breaker:
    """
    Stop calling one Valkey server for `retry_after` seconds after it failed.

    A circuit breaker, per process: while it is open every call fails at once
    with a ConnectionError, which ValkeyCache handles as any outage (reads and
    writes fail open, deletes raise). Then one call tries the server again; the
    others keep failing at once until it answers.
    """

    def __init__(
        self,
        retry_after: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.retry_after = retry_after
        self._clock = clock
        self._lock = threading.Lock()
        self._failed = False
        self._trying = False
        self._retry_at = float("-inf")

    def call[T](self, function: Callable[[], T]) -> T:
        with self._lock:
            if self._failed:
                if self._trying or self._clock() < self._retry_at:
                    message = (
                        f"Valkey failed less than {self.retry_after:g} seconds ago; "
                        "not called until then."
                    )
                    raise ValkeyConnectionError(message)
                self._trying = True
        answered = True
        try:
            return function()
        except OUTAGE_ERRORS:
            answered = False
            raise
        finally:
            self._settle(answered=answered)

    def _settle(self, *, answered: bool) -> None:
        with self._lock:
            self._trying = False
            self._failed = not answered
            if not answered:
                self._retry_at = self._clock() + self.retry_after


# One breaker per server, shared by the threads of a process: Django builds a
# cache backend per thread.
_breakers: dict[tuple[str, ...], Breaker] = {}


def breaker_for(servers: Iterable[str]) -> Breaker:
    # setdefault is atomic: two threads never get two breakers.
    return _breakers.setdefault(tuple(servers), Breaker(RETRY_AFTER))


class ValkeyCache(RedisCache):
    """
    Django's `RedisCache` for Valkey: a TTL on every key, and an outage policy.

    `timeout=None` means `MAX_TTL`, a top-level CACHES key: `volatile-lru` only
    evicts keys that have a TTL. MAX_TTL is the most a key lives when its writer
    sets no timeout; an explicit timeout is kept as given, even a longer one.
    Reads and writes fail open; deletes raise, except under
    FAIL_OPEN_DELETE_PREFIXES; `ping()` never fails open. Every call goes
    through the server's Breaker.
    See docs/security.md#valkey-outages and docs/ARCHITECTURE.md#caching.
    """

    def __init__(self, server: str | list[str], params: dict[str, object]) -> None:
        super().__init__(server, params)
        max_ttl = params.get("MAX_TTL", DEFAULT_MAX_TTL)
        if isinstance(max_ttl, bool) or not isinstance(max_ttl, int | float | str):
            message = f"CACHES MAX_TTL must be a number of seconds, not {max_ttl!r}."
            raise ImproperlyConfigured(message)
        self.max_ttl = int(max_ttl)
        self._breaker = breaker_for([server] if isinstance(server, str) else server)

    @override
    def get_backend_timeout(self, timeout: float | None = DEFAULT_TIMEOUT) -> int:
        backend_timeout = super().get_backend_timeout(timeout)
        return self.max_ttl if backend_timeout is None else int(backend_timeout)

    def ping(self) -> None:
        """
        Raise unless Valkey answers on the write connection (wrong credentials too).

        Django's cache API has no ping: this is `RedisCache.touch()` on PING_KEY,
        one EXPIRE, bypassing the fail-open `touch()` below.
        """
        self._breaker.call(partial(super().touch, PING_KEY))

    @override
    def get(
        self, key: str, default: object = None, version: int | None = None
    ) -> object:
        try:
            return self._breaker.call(partial(super().get, key, default, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("get", error)
            return default

    @override
    def get_many(
        self, keys: Iterable[str], version: int | None = None
    ) -> dict[str, object]:
        try:
            return self._breaker.call(partial(super().get_many, keys, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("get_many", error)
            return {}

    @override
    def has_key(self, key: str, version: int | None = None) -> bool:
        try:
            return self._breaker.call(partial(super().has_key, key, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("has_key", error)
            return False

    @override
    def set(
        self,
        key: str,
        value: object,
        timeout: float | None = DEFAULT_TIMEOUT,
        version: int | None = None,
    ) -> None:
        try:
            self._breaker.call(partial(super().set, key, value, timeout, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("set", error)

    @override
    def set_many(
        self,
        data: dict[str, object],
        timeout: float | None = DEFAULT_TIMEOUT,
        version: int | None = None,
    ) -> list[str]:
        try:
            return self._breaker.call(partial(super().set_many, data, timeout, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("set_many", error)
            # Django's contract: the keys that could not be stored.
            return list(data)

    @override
    def add(
        self,
        key: str,
        value: object,
        timeout: float | None = DEFAULT_TIMEOUT,
        version: int | None = None,
    ) -> bool:
        try:
            return self._breaker.call(
                partial(super().add, key, value, timeout, version)
            )
        except OUTAGE_ERRORS as error:
            outage_log.warn("add", error)
            # As on an empty cache. False would make allauth's rate-limit lock
            # wait a second and then answer 429 to every login.
            return True

    @override
    def touch(
        self,
        key: str,
        timeout: float | None = DEFAULT_TIMEOUT,
        version: int | None = None,
    ) -> bool:
        try:
            return self._breaker.call(partial(super().touch, key, timeout, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("touch", error)
            return False

    @override
    def incr(self, key: str, delta: int = 1, version: int | None = None) -> int:
        try:
            return self._breaker.call(partial(super().incr, key, delta, version))
        except OUTAGE_ERRORS as error:
            outage_log.warn("incr", error)
            # The documented answer for a key that does not exist.
            message = f"Key {key!r} not found."
            raise ValueError(message) from error

    @override
    def delete(self, key: str, version: int | None = None) -> bool:
        try:
            return self._breaker.call(partial(super().delete, key, version))
        except OUTAGE_ERRORS as error:
            if not key.startswith(FAIL_OPEN_DELETE_PREFIXES):
                raise
            outage_log.warn("delete", error)
            return False


def probe() -> None:
    """
    Raise unless the default cache answers; the readiness probe calls it.

    On Valkey this is `ValkeyCache.ping()`, which never fails open. `caches[...]`
    is the backend itself: `django.core.cache.cache` is a proxy, and no isinstance
    check matches it.
    """
    backend = caches[DEFAULT_CACHE_ALIAS]
    if isinstance(backend, ValkeyCache):
        backend.ping()
    else:
        backend.get(PROBE_KEY)
