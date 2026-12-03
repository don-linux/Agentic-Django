"""
Ninja's throttles, with the client IP from core.net.

AnonThrottle, UserThrottle and ScopedThrottle extend Ninja's AnonRateThrottle,
UserRateThrottle and SimpleRateThrottle. get_ident is core.net.get_client_ip
(TRUSTED_PROXY_COUNT, blank hops skipped). The rate is read once, when the
throttle is built, as Ninja does: the one passed to the constructor ("10/min",
as in Ninja's docs) or the scope's in NINJA_DEFAULT_THROTTLE_RATES. A test that
needs a low global rate serves the API from core/tests/throttled_urls.py
(the throttled_api fixture). Ninja does not catch cache errors: ValkeyCache
fails open, so while Valkey is down the throttles stop counting instead of
failing requests (docs/security.md#valkey-outages). See
https://django-ninja.dev/guide/throttling/ and django-ninja 1.8.0
ninja/throttling.py.
"""

from __future__ import annotations

import copy
from contextvars import ContextVar
from typing import TYPE_CHECKING
from typing import override

from ninja.throttling import AnonRateThrottle
from ninja.throttling import SimpleRateThrottle
from ninja.throttling import UserRateThrottle

from core.net import get_client_ip

if TYPE_CHECKING:
    from django.http import HttpRequest


# One throttle instance serves every request of a process (core/api/api.py), and
# Ninja's SimpleRateThrottle keeps key/history/now on it, which concurrent
# requests would share (https://github.com/vitalik/django-ninja/pull/1857, open).
# Each check runs on a copy kept in this ContextVar, which every thread and every
# asyncio task sees on its own. Ninja calls wait() right after allow_request() in
# the same thread or task (ninja/operation.py);
# core/tests/ninja/test_throttle_call_order.py pins that order, and
# core/tests/ninja/test_throttle_state.py the isolation.
_WORKERS: ContextVar[dict[int, PerRequestStateMixin]] = ContextVar("throttle_workers")


class IdentMixin(SimpleRateThrottle):
    @override
    def get_ident(self, request: HttpRequest) -> str:
        return get_client_ip(request)


class PerRequestStateMixin(SimpleRateThrottle):
    """Checks each request on a copy of the shared throttle, one per context."""

    @override
    def allow_request(self, request: HttpRequest) -> bool:
        worker = copy.copy(self)
        # A new mapping, not one changed in place: a task starts with a copy of
        # its parent's context, and must not change what the parent sees.
        _WORKERS.set({**_WORKERS.get({}), id(self): worker})
        return super(PerRequestStateMixin, worker).allow_request(request)

    @override
    def wait(self) -> float | None:
        worker = _WORKERS.get({}).get(id(self), self)
        return super(PerRequestStateMixin, worker).wait()


class AnonThrottle(IdentMixin, PerRequestStateMixin, AnonRateThrottle):
    pass


class UserThrottle(IdentMixin, PerRequestStateMixin, UserRateThrottle):
    pass


class ScopedThrottle(IdentMixin, PerRequestStateMixin, SimpleRateThrottle):
    """SimpleRateThrottle for a named per-endpoint scope, per user or client IP."""

    def __init__(self, rate: str | None = None, scope: str | None = None) -> None:
        if scope is not None:
            self.scope = scope
        super().__init__(rate)

    @override
    def get_cache_key(self, request: HttpRequest) -> str:
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            ident = str(user.pk)
        else:
            ident = self.get_ident(request)
        return self.cache_format % {"scope": self.scope, "ident": ident}
