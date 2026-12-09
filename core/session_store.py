"""
The session engine (SESSION_ENGINE): Django's cached_db, deleting the cache first.

Django's cached_db deletes a session's database row, then its cached copy, and
its flush() empties the session before deleting it. When Valkey is down the
cache delete fails and the request with it, but by then the row is gone (or
saved empty): the session stops working during the outage, and once Valkey is
back its cached copy signs the client in again until the copy expires. A
logout, or an end of session from the session list, that answered 500 had
half happened. Here the cached copy goes first, before the session is emptied
or its row deleted: when that fails nothing has changed, and the session keeps
working, during the outage and after, until the client retries.
See docs/security.md#valkey-outages.

A key Django could not have made (characters outside VALID_KEY_CHARS, or
longer than the session_key column) is no session, the same as an unknown
key, before the cache or the database sees it. Django checks only a key's
length: a token or cookie with a space, a control character or 300 characters
reached the cache, whose CacheKeyWarning ends the request (or floods the log
with one warning per request), and a NUL reached PostgreSQL, a 500 on every
page for that cookie (Django ticket #37478).

The template serves WSGI only (config/wsgi.py): Django's async variants, which
nothing calls, are left as they are.
"""

from __future__ import annotations

from typing import override

from django.conf import settings
from django.contrib.sessions.backends import cached_db
from django.contrib.sessions.backends.base import VALID_KEY_CHARS
from django.core.cache import caches

# The session_key column of AbstractBaseSession (django_session).
_KEY_MAX_LENGTH = 40


def _is_well_formed(session_key: str | None) -> bool:
    # A key Django could have made: get_random_string over VALID_KEY_CHARS.
    return (
        session_key is not None
        and len(session_key) <= _KEY_MAX_LENGTH
        and set(session_key) <= set(VALID_KEY_CHARS)
    )


class SessionStore(cached_db.SessionStore):
    def __init__(self, session_key: str | None = None) -> None:
        super().__init__(session_key if _is_well_formed(session_key) else None)

    @override
    def exists(self, session_key: str) -> bool:
        # allauth looks an app token up with exists() before it opens the session.
        return _is_well_formed(session_key) and super().exists(session_key)

    def _delete_cached_copy(self, session_key: str | None) -> None:
        # Raises during an outage, before anything else is touched.
        if session_key is not None:
            cache = caches[settings.SESSION_CACHE_ALIAS]
            cache.delete(self.cache_key_prefix + session_key)

    @override
    def delete(self, session_key: str | None = None) -> None:
        self._delete_cached_copy(
            self.session_key if session_key is None else session_key
        )
        # Django's order next: the row, then the cache again, which also removes
        # a copy that a request loaded from the row in between.
        super().delete(session_key)

    @override
    def flush(self) -> None:
        self._delete_cached_copy(self.session_key)
        super().flush()
