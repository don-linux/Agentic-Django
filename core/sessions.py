"""
Session lifetimes: an idle timeout and an absolute one.

Django ends a session SESSION_COOKIE_AGE after it was last saved, and saves it
only when its data changes: a client that only reads would be signed out while
in use, and a session whose data keeps changing would never end. So every
signed-in session records when it logged in and when it was last used, and
ends once it has been idle for SESSION_COOKIE_AGE or alive for
SESSION_ABSOLUTE_AGE, whichever comes first. App clients reach their session
through LifetimeSessionTokenStrategy, staff through SessionLifetimeMiddleware.
See docs/security.md#session-lifetime.

Both also keep the session key through a SECRET_KEY rotation (rekey_password_hash).
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING
from typing import override

from allauth.headless.tokens.strategies.sessions import SessionTokenStrategy
from allauth.usersessions.models import UserSession
from django.conf import settings
from django.contrib.auth import HASH_SESSION_KEY
from django.contrib.auth import SESSION_KEY
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.utils.crypto import constant_time_compare

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.contrib.sessions.backends.base import SessionBase
    from django.http import HttpRequest
    from django.http import HttpResponseBase

LOGGED_IN_AT = "_session_logged_in_at"
SEEN_AT = "_session_seen_at"
# How old the last-seen time may get before a request saves it again: one
# write an hour per active session instead of one per request. A session ends
# up to this long before SESSION_COOKIE_AGE has passed since its last request.
SEEN_RESOLUTION = 3600
# The session key whose UserSession row this session already has.
RECORDED_AS = "_session_recorded_as"


def start_clock(session: SessionBase) -> None:
    """Count both limits of `session` from now."""
    now = int(time.time())
    session[LOGGED_IN_AT] = now
    session[SEEN_AT] = now


def keep_alive(session: SessionBase) -> bool:
    """
    Return False when the signed-in `session` has outlived a limit; the caller
    ends it. Otherwise record this use, at most once per SEEN_RESOLUTION.

    A session without a user is left alone: allauth times its pending flows.
    """
    if SESSION_KEY not in session:
        return True
    logged_in_at = session.get(LOGGED_IN_AT)
    seen_at = session.get(SEEN_AT)
    if not isinstance(logged_in_at, int) or not isinstance(seen_at, int):
        # Signed in before the limits existed: they count from its next use.
        start_clock(session)
        return True
    now = int(time.time())
    if (
        now - logged_in_at >= settings.SESSION_ABSOLUTE_AGE
        or now - seen_at >= settings.SESSION_COOKIE_AGE
    ):
        return False
    if now - seen_at >= SEEN_RESOLUTION:
        session[SEEN_AT] = now
    return True


def rekey_password_hash(session: SessionBase) -> None:
    """
    Re-sign the password hash of `session` with SECRET_KEY if a key in
    SECRET_KEY_FALLBACKS signed it, keeping the session key.

    Django's get_user() accepts such a session but moves it to a new session key.
    The token of an app client is that key, and no API response tells the client
    the new one. A browser gets it in a cookie, which it loses when the request
    comes from a Server Component or several go out at once. Without this, rotating
    SECRET_KEY as docs/security.md describes would sign them out. A hash no key verifies
    (the password changed) is left for get_user() to refuse. Costs one query per
    request only while SECRET_KEY_FALLBACKS is set.
    """
    session_hash = session.get(HASH_SESSION_KEY)
    # login() stores the user's primary key as a string.
    user_id = session.get(SESSION_KEY)
    if not (
        settings.SECRET_KEY_FALLBACKS
        and isinstance(session_hash, str)
        and isinstance(user_id, str)
    ):
        return
    user = get_user_model()._default_manager.filter(pk=user_id).first()
    if user is not None and any(
        constant_time_compare(session_hash, fallback_hash)
        for fallback_hash in user.get_session_auth_fallback_hash()
    ):
        session[HASH_SESSION_KEY] = user.get_session_auth_hash()


def start_clock_on_login(*, request: HttpRequest, **_: object) -> None:
    """user_logged_in receiver: Django has just given the login a new session."""
    start_clock(request.session)


class LifetimeSessionTokenStrategy(SessionTokenStrategy):
    """
    allauth's session tokens (HEADLESS_TOKEN_STRATEGY), ended at the limits.

    allauth answers an ended token like an unknown one: 410 under /_allauth/,
    and the API answers 401.
    """

    @override
    def lookup_session(self, session_token: str) -> SessionBase | None:
        session = super().lookup_session(session_token)
        if session is None:
            return None
        if not keep_alive(session):
            session.delete()
            return None
        rekey_password_hash(session)
        if session.modified:
            session.save()
        return session


class SessionLifetimeMiddleware:
    """
    End a cookie session (a browser client's and the admin's) at the limits.

    After SessionMiddleware, which saves a session marked as used and sends the
    cookie again with a new expiry, and before AuthenticationMiddleware.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        if keep_alive(request.session):
            rekey_password_hash(request.session)
        else:
            request.session.flush()
        return self.get_response(request)


class SessionRecordMiddleware:
    """
    Give a signed-in cookie session its allauth UserSession row.

    allauth records a session when allauth logs the user in, which covers every
    app token. The admin logs in through Django, and Django gives a session a
    new key when its user changes the password there, so neither has a row
    then. This middleware records the session once per key, after the view, so
    the login request itself is recorded: no query on any other request, where
    USERSESSIONS_TRACK_ACTIVITY would write one per request. Only for the user
    the session is signed in as, never for another user's token sent with it.
    See docs/security.md#session-list.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        response = self.get_response(request)
        session = request.session
        user = request.user
        # The session's own user: an X-Session-Token makes request.user the
        # token's user (allauth's Ninja auth) and leaves the cookie session.
        if (
            isinstance(user, AbstractBaseUser)
            and session.get(SESSION_KEY) == str(user.pk)
            and session.session_key
            and session.get(RECORDED_AS) != session.session_key
        ):
            # request.user and request.session, which the condition checked.
            UserSession.objects.create_from_request(request)
            session[RECORDED_AS] = session.session_key
        return response
