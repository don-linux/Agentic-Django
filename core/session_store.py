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

The template serves WSGI only (config/wsgi.py): Django's async variants, which
nothing calls, are left as they are.
"""

from __future__ import annotations

from typing import override

from django.conf import settings
from django.contrib.sessions.backends import cached_db
from django.core.cache import caches


class SessionStore(cached_db.SessionStore):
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
