"""
Session lifetimes: an idle timeout and an absolute one.

Django ends a session SESSION_COOKIE_AGE after it was last saved, and saves it
only when its data changes: a client that only reads would be signed out while
in use, and a session whose data keeps changing would never end. So a session in
use is saved again each 1% of that age, which makes it an idle timeout to within
1%, and ends SESSION_ABSOLUTE_AGE after its login. An app's session has limits of its
own (SESSION_APP_*). App clients reach their session through
LifetimeSessionTokenStrategy, cookies go through SessionLifetimeMiddleware.
See docs/security.md#session-lifetime.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING
from typing import override

from allauth.headless.tokens.strategies.sessions import SessionTokenStrategy
from allauth.usersessions.models import UserSession
from django.conf import settings
from django.contrib.auth import SESSION_KEY
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.signals import user_logged_in
from django.contrib.sessions.exceptions import SessionInterrupted
from django.dispatch import receiver

from core.session_store import IS_APP
from core.session_store import SessionStore

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.contrib.sessions.backends.base import SessionBase
    from django.http import HttpRequest
    from django.http import HttpResponseBase

LOGGED_IN_AT = "_session_logged_in_at"
SEEN_AT = "_session_seen_at"
# The session key whose UserSession row this session already has.
RECORDED_AS = "_session_recorded_as"


def keep_alive(session: SessionBase) -> bool:
    """
    Return False when the signed-in `session` has outlived its absolute limit; the
    caller ends it. Otherwise record this use, unless it was recorded lately.

    A session without a user is left alone: allauth times its pending flows.
    """
    if SESSION_KEY not in session:
        return True
    now = int(time.time())
    absolute_age = (
        settings.SESSION_APP_ABSOLUTE_AGE
        if IS_APP in session
        else settings.SESSION_ABSOLUTE_AGE
    )
    if now - session.get(LOGGED_IN_AT, 0) >= absolute_age:
        return False
    if now - session.get(SEEN_AT, 0) >= session.get_session_cookie_age() / 100:
        session[SEEN_AT] = now
    return True


@receiver(user_logged_in)
def _start_clock(*, request: HttpRequest, **_: object) -> None:
    # Django has just given the login a new session.
    request.session[LOGGED_IN_AT] = request.session[SEEN_AT] = int(time.time())
    # allauth lists it next, and Django would save its user only after the response:
    # a request that lists the sessions in between would find one without a user,
    # and unlist it for good.
    request.session.save()


class LifetimeSessionTokenStrategy(SessionTokenStrategy):
    """
    allauth's session tokens (HEADLESS_TOKEN_STRATEGY), ended at the limits.

    allauth answers an ended token like an unknown one: 410 under /_allauth/,
    and the API answers 401.
    """

    @override
    def create_session_token(self, request: HttpRequest) -> str:
        request.session[IS_APP] = True
        return super().create_session_token(request)

    @override
    def lookup_session(self, session_token: str) -> SessionBase | None:
        session = super().lookup_session(session_token)
        # A browser's cookie holds a session key too. As a token it would become an
        # app's session, which lasts longer, and its owner's cookie would stop working.
        if session is None or IS_APP not in session:
            return None
        if not keep_alive(session):
            session.delete()
            return None
        if session.modified:
            try:
                session.save()
            except SessionInterrupted:
                # Another request ended it since the lookup.
                return None
        return session


class SessionLifetimeMiddleware:
    """
    End a cookie session (a browser client's and the admin's) at the limits.

    After SessionMiddleware, which saves a session marked as used and sends the
    cookie again with a new expiry, and before AuthenticationMiddleware.

    An app's token is its session's key, so as a cookie it would open the admin for
    whoever read a staff member's: it counts as an unknown cookie.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        if IS_APP in request.session:
            request.session = SessionStore()
        elif not keep_alive(request.session):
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
