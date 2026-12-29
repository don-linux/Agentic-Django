"""Ninja's throttles, safe with threads.

Ninja keeps the state of each check (key, history, time) on the throttle, and one
throttle serves every request of the process, so two threads would mix up their
counts (https://github.com/vitalik/django-ninja/pull/1857, open). threading.local
gives each thread its own copy. Import the throttles from here, not from
ninja.throttling. An endpoint with a limit of its own subclasses UserThrottle with a
scope; see docs/api.md#throttling.
"""

from threading import local

from ninja.throttling import AnonRateThrottle
from ninja.throttling import UserRateThrottle


class AnonThrottle(local, AnonRateThrottle):
    """Limits anonymous requests by client IP."""


class UserThrottle(local, UserRateThrottle):
    """Limits signed-in requests by user, and anonymous ones by client IP."""
