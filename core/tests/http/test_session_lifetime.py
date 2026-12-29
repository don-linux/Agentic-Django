"""
Sessions end after a time without a request, or a longer one after their login.

The documented limits (docs/security.md#session-lifetime): an app's token lasts longer
than a cookie session, the staff's included.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.contrib.sessions.models import Session
from django.test import Client
from django.urls import reverse

from apps.users.adapters import AccountAdapter
from apps.users.tests.factories import UserFactory
from core import sessions
from core.sessions import LOGGED_IN_AT
from core.tests.accounts import session_token

if TYPE_CHECKING:
    from django.contrib.sessions.backends.base import SessionBase

    from core.tests.clock import Clock

pytestmark = pytest.mark.django_db

DAY = 24 * 60 * 60
IDLE = 14 * DAY
SAVED_EVERY = IDLE // 100
ABSOLUTE = 30 * DAY
COOKIE_IDLE = 7 * DAY
COOKIE_ABSOLUTE = 14 * DAY
ME_URL = "/api/v1/users/me/"
SESSION_URL = "/_allauth/app/v1/auth/session"


def _me(token: str) -> int:
    return Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code


def _saved_expiry(token: str) -> object:
    return Session.objects.get(session_key=token).expire_date


def test_a_token_used_within_the_idle_timeout_still_works(clock: Clock) -> None:
    token = session_token("a@example.com")
    clock.advance(IDLE - 1)

    assert _me(token) == HTTPStatus.OK


def test_a_token_unused_for_the_idle_timeout_is_refused(clock: Clock) -> None:
    token = session_token("a@example.com")
    clock.advance(IDLE)

    assert _me(token) == HTTPStatus.UNAUTHORIZED


def test_allauth_answers_an_idle_token_as_an_ended_session(clock: Clock) -> None:
    token = session_token("a@example.com")
    clock.advance(IDLE)

    response = Client().get(SESSION_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.GONE


def test_using_a_token_restarts_the_idle_timeout(clock: Clock) -> None:
    token = session_token("a@example.com")
    clock.advance(IDLE - 1)
    assert _me(token) == HTTPStatus.OK
    clock.advance(IDLE - 1)

    assert _me(token) == HTTPStatus.OK


def test_an_active_token_ends_at_the_absolute_lifetime(clock: Clock) -> None:
    token = session_token("a@example.com")
    clock.advance(IDLE - 1)
    assert _me(token) == HTTPStatus.OK
    clock.advance(IDLE - 1)
    assert _me(token) == HTTPStatus.OK
    clock.advance(ABSOLUTE - 2 * (IDLE - 1))

    assert _me(token) == HTTPStatus.UNAUTHORIZED
    assert not Session.objects.filter(session_key=token).exists()


def test_a_use_is_saved_at_most_once_per_resolution(clock: Clock) -> None:
    token = session_token("a@example.com")
    after_login = _saved_expiry(token)
    clock.advance(SAVED_EVERY - 1)
    assert _me(token) == HTTPStatus.OK
    assert _saved_expiry(token) == after_login
    clock.advance(1)

    assert _me(token) == HTTPStatus.OK
    assert _saved_expiry(token) != after_login


def test_a_session_without_a_login_time_is_ended() -> None:
    token = session_token("a@example.com")
    session = Session.objects.get(session_key=token)
    data = session.get_decoded()
    del data[LOGGED_IN_AT]
    Session.objects.save(token, data, session.expire_date)

    assert _me(token) == HTTPStatus.UNAUTHORIZED


def test_a_request_that_loses_its_session_while_saving_it_is_401(
    clock: Clock, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = session_token("a@example.com")
    clock.advance(SAVED_EVERY)

    keep_alive = sessions.keep_alive

    def ended_meanwhile(session: SessionBase) -> bool:
        alive = keep_alive(session)
        # Not for the empty cookie session, which passes here first.
        if session.session_key == token:
            Session.objects.filter(session_key=token).delete()
        return alive

    # Runs between the lookup of the session and its save.
    monkeypatch.setattr(sessions, "keep_alive", ended_meanwhile)

    assert _me(token) == HTTPStatus.UNAUTHORIZED


def test_an_account_request_that_loses_its_session_is_400(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    token = session_token("a@example.com")

    def ended_meanwhile(_adapter: AccountAdapter) -> str:
        Session.objects.filter(session_key=token).delete()
        return "ABCD-EFGH"

    # allauth asks for the code while it holds the session, and saves it afterwards.
    monkeypatch.setattr(AccountAdapter, "generate_password_reset_code", ended_meanwhile)

    response = Client().post(
        "/_allauth/app/v1/auth/password/request",
        {"email": "a@example.com"},
        content_type="application/json",
        headers={"X-Session-Token": token},
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_a_staff_cookie_session_ends_after_the_idle_timeout(clock: Clock) -> None:
    client = Client()
    client.force_login(UserFactory.create(is_staff=True))
    index = reverse("admin:index")
    clock.advance(COOKIE_IDLE - 1)
    assert client.get(index).status_code == HTTPStatus.OK
    clock.advance(COOKIE_IDLE)

    response = client.get(index)

    assert response.status_code == HTTPStatus.FOUND
    assert response["Location"].startswith(reverse("admin:login"))


def test_a_staff_cookie_session_ends_at_the_absolute_lifetime(clock: Clock) -> None:
    client = Client()
    client.force_login(UserFactory.create(is_staff=True))
    index = reverse("admin:index")
    for _ in range(2):
        clock.advance(COOKIE_IDLE - 1)
        assert client.get(index).status_code == HTTPStatus.OK
    clock.advance(COOKIE_ABSOLUTE - 2 * (COOKIE_IDLE - 1))

    assert client.get(index).status_code == HTTPStatus.FOUND
