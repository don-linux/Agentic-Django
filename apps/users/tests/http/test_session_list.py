"""
Every signed-in session has an allauth.usersessions row, so a user can list and
end their sessions and a sign-out reads only that user's sessions.

See docs/security.md#session-list.
"""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from allauth.usersessions.models import UserSession
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.users.services import user_sign_out
from apps.users.tests.factories import UserFactory
from core.sessions import RECORDED_AS
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from apps.users.models import User

pytestmark = pytest.mark.django_db

SESSIONS_URL = "/_allauth/app/v1/auth/sessions"
ME_URL = "/api/v1/users/me/"
NEW_PASSWORD = f"{PASSWORD}-changed"
BY_KEY = re.compile(r'WHERE .*"django_session"\."session_key" (=|IN) ')
# A phone and a laptop.
DEVICES = 2


def _staff() -> User:
    user = UserFactory.create(
        email="staff@example.com", password=PASSWORD, is_staff=True, is_superuser=True
    )
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=True
    )
    return user


def _admin_client(staff: User) -> Client:
    client = Client()
    response = client.post(
        reverse("admin:login"), {"username": staff.email, "password": PASSWORD}
    )
    assert response.status_code == HTTPStatus.FOUND
    return client


def _recorded(client: Client) -> bool:
    return UserSession.objects.filter(session_key=client.session.session_key).exists()


def test_an_app_login_is_listed_and_another_session_can_be_ended() -> None:
    user = verified_user("listed@example.com")
    phone = log_in(user)
    laptop = log_in(user)
    client = Client(headers={"X-Session-Token": phone})

    listed = client.get(SESSIONS_URL)

    assert listed.status_code == HTTPStatus.OK
    sessions = listed.json()["data"]
    assert len(sessions) == DEVICES
    [other] = [s for s in sessions if not s["is_current"]]
    ended = client.delete(
        SESSIONS_URL, {"sessions": [other["id"]]}, content_type="application/json"
    )
    assert ended.status_code == HTTPStatus.OK
    assert Client().get(ME_URL, HTTP_X_SESSION_TOKEN=laptop).status_code == (
        HTTPStatus.UNAUTHORIZED
    )
    assert client.get(ME_URL).status_code == HTTPStatus.OK


def test_another_users_session_cannot_be_ended() -> None:
    mine = Client(headers={"X-Session-Token": log_in(verified_user("me@example.com"))})
    theirs = log_in(verified_user("them@example.com"))
    target = UserSession.objects.get(session_key=theirs).pk

    refused = mine.delete(
        SESSIONS_URL, {"sessions": [target]}, content_type="application/json"
    )

    assert refused.status_code == HTTPStatus.BAD_REQUEST
    assert Client().get(ME_URL, HTTP_X_SESSION_TOKEN=theirs).status_code == (
        HTTPStatus.OK
    )


def test_an_admin_login_is_recorded_by_the_login_request() -> None:
    client = _admin_client(_staff())

    # The login response itself: no later request is needed.
    assert _recorded(client)


def test_a_session_the_admin_gave_a_new_key_is_recorded_again() -> None:
    staff = _staff()
    client = _admin_client(staff)
    old_key = client.session.session_key

    # Django's update_session_auth_hash gives the session a new key.
    changed = client.post(
        reverse("admin:password_change"),
        {
            "old_password": PASSWORD,
            "new_password1": NEW_PASSWORD,
            "new_password2": NEW_PASSWORD,
        },
    )

    assert changed.status_code == HTTPStatus.FOUND
    assert client.session.session_key != old_key
    assert _recorded(client)
    user_sign_out(user=staff)
    assert client.get(reverse("admin:index")).status_code == HTTPStatus.FOUND


def test_a_cookie_session_is_recorded_for_its_own_user_not_a_token_sent_with_it() -> (
    None
):
    staff = _staff()
    admin = _admin_client(staff)
    # A session from before allauth.usersessions was installed: no row yet.
    UserSession.objects.filter(session_key=admin.session.session_key).delete()
    session = admin.session
    del session[RECORDED_AS]
    session.save()
    other = verified_user("other@example.com")
    token = log_in(other)

    assert admin.get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code == HTTPStatus.OK
    admin.get(reverse("admin:index"))

    listed = Client(headers={"X-Session-Token": token}).get(SESSIONS_URL)
    assert len(listed.json()["data"]) == 1
    user_sign_out(user=staff)
    assert admin.get(reverse("admin:index")).status_code == HTTPStatus.FOUND


def test_a_recorded_cookie_session_costs_no_query_afterwards() -> None:
    client = _admin_client(_staff())

    with CaptureQueriesContext(connection) as queries:
        client.get(reverse("admin:index"))

    assert not [q for q in queries if "usersessions" in q["sql"]]


def test_signing_out_reads_no_other_users_session() -> None:
    leaving = verified_user("leaving@example.com")
    token = log_in(leaving)
    for number in range(3):
        log_in(verified_user(f"staying{number}@example.com"))

    with CaptureQueriesContext(connection) as queries:
        user_sign_out(user=leaving)

    # Only by key: signing out must not read or decode other sessions.
    session_reads = [q["sql"] for q in queries if '"django_session"' in q["sql"]]
    assert session_reads
    assert all(BY_KEY.search(sql) for sql in session_reads), session_reads
    assert Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code == (
        HTTPStatus.UNAUTHORIZED
    )
