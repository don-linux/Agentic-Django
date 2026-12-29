"""
The session engine (SESSION_ENGINE): Django's database sessions, with an idle timeout
of their own for apps, a session key that outlives a SECRET_KEY rotation, and two 500s
less.

Sessions live in PostgreSQL only. A copy in Valkey (Django's cached_db) would make
logout fail while Valkey is down, and a request that saves its session while that
session is being ended would write the copy back: the ended session works again.
See docs/security.md#session-lifetime.
"""

from __future__ import annotations

from typing import override

from django.conf import settings
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth import SESSION_KEY
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends import db
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.utils.crypto import constant_time_compare

# Marks the session of an app client, which lasts longer than a browser's.
IS_APP = "_session_is_app"


def rekey_password_hash(data: dict[str, object]) -> bool:
    """
    Re-sign the password hash of a session with SECRET_KEY if a key in
    SECRET_KEY_FALLBACKS signed it, and return whether it did.

    Django's get_user() accepts such a session but moves it to a new session key. The
    token of an app is that key, and allauth calls get_user() on every session of a
    user to list them: nobody would tell each device its new key, so rotating
    SECRET_KEY as docs/security.md describes would sign them out. A hash no key
    verifies (the password changed) is left for get_user() to refuse. Costs one query
    per session read, only while SECRET_KEY_FALLBACKS is set.
    """
    session_hash = data.get(HASH_SESSION_KEY)
    # login() stores the user's primary key as a string.
    user_id = data.get(SESSION_KEY)
    if not (
        settings.SECRET_KEY_FALLBACKS
        and isinstance(session_hash, str)
        and isinstance(user_id, str)
    ):
        return False
    user = get_user_model()._default_manager.filter(pk=user_id).first()
    if user is None or not any(
        constant_time_compare(session_hash, fallback_hash)
        for fallback_hash in user.get_session_auth_fallback_hash()
    ):
        return False
    data[HASH_SESSION_KEY] = user.get_session_auth_hash()
    return True


class SessionStore(db.SessionStore):
    def __init__(self, session_key: str | None = None) -> None:
        # A quoted cookie can hold a NUL ("\000"), which PostgreSQL refuses: Django
        # answered 500 on every page (Django ticket #37478). No key has one.
        super().__init__(None if "\0" in (session_key or "") else session_key)

    @override
    def get_session_cookie_age(self) -> int:
        # The idle timeout: Django sets the session to expire this long after a save.
        # A method to override in a custom engine
        # (https://docs.djangoproject.com/en/stable/topics/http/sessions/).
        if IS_APP in self:
            return settings.SESSION_APP_IDLE_AGE
        return settings.SESSION_COOKIE_AGE

    @override
    def load(self) -> dict[str, object]:
        data = super().load()
        if rekey_password_hash(data):
            self.modified = True
        return data

    @override
    def save(self, must_create: bool = False) -> None:
        try:
            super().save(must_create=must_create)
        except UpdateError as error:
            # Another request ended the session. Django's middleware answers a cookie
            # with this error, a 400; allauth saves a token's session outside it.
            message = "The session ended before the request completed."
            raise SessionInterrupted(message) from error
