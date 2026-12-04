"""
A shared throttle keeps each check's state apart, across threads and tasks.

Ninja keeps one throttle instance per API and stores a check's key, history and
time on it (vitalik/django-ninja#1857, open). core.api.throttling runs each
check on a copy held in a ContextVar, which threads and asyncio tasks each see
on their own.
"""

from __future__ import annotations

import asyncio
import threading
import time
from typing import TYPE_CHECKING

from ninja.throttling import AnonRateThrottle

from core.api.throttling import AnonThrottle

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django.test import RequestFactory

# The window of a 1/min rate.
WINDOW_SECONDS = 60
# How long ago the client that is already throttled made its one request.
SECONDS_SINCE_LAST = 50
LIMITED = "198.51.100.1"
FRESH = "198.51.100.2"


def _throttle_with_one_limited_client(
    rf: RequestFactory,
) -> tuple[AnonThrottle, HttpRequest, HttpRequest]:
    throttle = AnonThrottle("1/min")
    limited = rf.get("/", REMOTE_ADDR=LIMITED)
    key = throttle.get_cache_key(limited)
    assert key is not None
    # Ninja's clock is time.time (SimpleRateThrottle.timer).
    throttle.cache.set(key, [time.time() - SECONDS_SINCE_LAST], WINDOW_SECONDS)
    return throttle, limited, rf.get("/", REMOTE_ADDR=FRESH)


def _waited_for_the_limited_client(wait: float | None) -> bool:
    # The limited client has about WINDOW - SECONDS_SINCE_LAST seconds left; a
    # fresh client's history would give a whole window.
    return wait is not None and wait < WINDOW_SECONDS - SECONDS_SINCE_LAST + 5


def test_interleaved_async_checks_keep_their_own_state(rf: RequestFactory) -> None:
    throttle, limited, fresh = _throttle_with_one_limited_client(rf)

    async def run() -> float | None:
        limited_checked = asyncio.Event()
        fresh_checked = asyncio.Event()

        async def check_limited() -> float | None:
            assert not throttle.allow_request(limited)
            limited_checked.set()
            await fresh_checked.wait()
            return throttle.wait()

        async def check_fresh() -> None:
            await limited_checked.wait()
            assert throttle.allow_request(fresh)
            fresh_checked.set()

        wait, _ = await asyncio.gather(check_limited(), check_fresh())
        return wait

    assert _waited_for_the_limited_client(asyncio.run(run()))


def test_concurrent_threads_keep_their_own_state(rf: RequestFactory) -> None:
    throttle, limited, fresh = _throttle_with_one_limited_client(rf)
    both_checked = threading.Barrier(2, timeout=5)
    waits: dict[str, float | None] = {}

    def check(request: HttpRequest, name: str) -> None:
        throttle.allow_request(request)
        both_checked.wait()
        waits[name] = throttle.wait()

    threads = [
        threading.Thread(target=check, args=(limited, "limited")),
        threading.Thread(target=check, args=(fresh, "fresh")),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert _waited_for_the_limited_client(waits["limited"])
    assert not _waited_for_the_limited_client(waits["fresh"])


def test_ninja_throttles_still_keep_check_state_on_the_shared_instance(
    rf: RequestFactory,
) -> None:
    # The canary: when vitalik/django-ninja#1857 ships, a plain Ninja throttle
    # no longer stores the history on itself and this fails. Then delete
    # PerRequestStateMixin and this module, and update docs/typing.md.
    throttle = AnonRateThrottle("1/min")

    throttle.allow_request(rf.get("/", REMOTE_ADDR=FRESH))

    assert "history" in vars(throttle)
