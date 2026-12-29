"""
The session engine (SESSION_ENGINE): Django's database sessions, minus one 500.

Sessions live in PostgreSQL only. A copy in Valkey (Django's cached_db) would make
logout fail while Valkey is down, and a request that saves its session while that
session is being ended would write the copy back: the ended session works again.
See docs/security.md#session-lifetime.
"""

from __future__ import annotations

from django.contrib.sessions.backends import db


class SessionStore(db.SessionStore):
    def __init__(self, session_key: str | None = None) -> None:
        # A quoted cookie can hold a NUL ("\000"), which PostgreSQL refuses: Django
        # answered 500 on every page (Django ticket #37478). No key has one.
        super().__init__(None if "\0" in (session_key or "") else session_key)
