"""What an app client does with an account, end to end, through literal paths."""

from __future__ import annotations

import re
from http import HTTPStatus

import pytest
from django.core import mail
from django.test import Client

from apps.users.models import User
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
LOGIN_URL = "/_allauth/app/v1/auth/login"
SESSION_URL = "/_allauth/app/v1/auth/session"
CHANGE_URL = "/_allauth/app/v1/account/password/change"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
ME_URL = "/api/v1/users/me/"
NEW_PASSWORD = f"{PASSWORD}-changed"


def _code() -> str:
    body = str(mail.outbox[-1].body)
    match = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)$", body)
    assert match is not None, body
    return match.group(1)


def _login(email: str, password: str):
    return Client().post(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )


def test_sign_up_verify_log_in_edit_the_profile_and_log_out() -> None:
    client = Client()
    email = "journey@example.com"
    pending = client.post(
        SIGNUP_URL,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    ).json()["meta"]["session_token"]
    verified = client.post(
        VERIFY_URL,
        {"key": _code()},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=pending,
    )
    assert verified.status_code == HTTPStatus.OK

    login = _login(email, PASSWORD)
    assert login.status_code == HTTPStatus.OK
    token = login.json()["meta"]["session_token"]
    me = client.get(ME_URL, HTTP_X_SESSION_TOKEN=token)
    assert me.status_code == HTTPStatus.OK
    assert me.json()["id"] == str(User.objects.get(email=email).public_id)

    patched = client.patch(
        ME_URL,
        {"name": "Ada"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )
    assert patched.status_code == HTTPStatus.OK
    assert client.get(ME_URL, HTTP_X_SESSION_TOKEN=token).json()["name"] == "Ada"

    logout = client.delete(SESSION_URL, HTTP_X_SESSION_TOKEN=token)
    # allauth headless answers a logout with the state it leaves: 401, signed out.
    assert logout.status_code == HTTPStatus.UNAUTHORIZED
    assert logout.json()["meta"]["is_authenticated"] is False
    assert client.get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code == (
        HTTPStatus.UNAUTHORIZED
    )


def test_logging_out_ends_only_that_session() -> None:
    user = verified_user("two-devices@example.com")
    phone, laptop = log_in(user), log_in(user)

    Client().delete(SESSION_URL, HTTP_X_SESSION_TOKEN=phone)

    assert Client().get(ME_URL, HTTP_X_SESSION_TOKEN=phone).status_code == (
        HTTPStatus.UNAUTHORIZED
    )
    assert (
        Client().get(ME_URL, HTTP_X_SESSION_TOKEN=laptop).status_code == HTTPStatus.OK
    )


def test_a_logged_in_user_changes_the_password_and_logs_in_with_the_new_one() -> None:
    user = verified_user("new-password@example.com")
    token = log_in(user)

    changed = Client().post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert changed.status_code == HTTPStatus.OK, changed.content
    assert _login(user.email, PASSWORD).status_code == HTTPStatus.BAD_REQUEST
    assert _login(user.email, NEW_PASSWORD).status_code == HTTPStatus.OK


def test_a_password_change_ends_the_sessions_of_the_old_password() -> None:
    user = verified_user("stolen-token@example.com")
    stolen, own = log_in(user), log_in(user)

    changed = Client().post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=own,
    )

    assert changed.status_code == HTTPStatus.OK, changed.content
    for token in (stolen, own):
        me = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)
        assert me.status_code == HTTPStatus.UNAUTHORIZED


def test_the_password_change_needs_the_current_password() -> None:
    user = verified_user("wrong-current@example.com")
    token = log_in(user)

    refused = Client().post(
        CHANGE_URL,
        {"current_password": "not-the-password", "new_password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert refused.status_code == HTTPStatus.BAD_REQUEST
    assert _login(user.email, PASSWORD).status_code == HTTPStatus.OK


def test_the_password_change_needs_a_session() -> None:
    response = Client().post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_a_user_adds_an_email_verifies_it_makes_it_primary_and_logs_in_with_it() -> (
    None
):
    token = log_in(verified_user("first@example.com"))
    client = Client(headers={"x-session-token": token})
    reauth = client.post(
        REAUTH_URL, {"password": PASSWORD}, content_type="application/json"
    )
    added = client.post(
        EMAIL_URL, {"email": "second@example.com"}, content_type="application/json"
    )
    verified = client.post(
        VERIFY_URL, {"key": _code()}, content_type="application/json"
    )
    primary = client.patch(
        EMAIL_URL,
        {"email": "second@example.com", "primary": True},
        content_type="application/json",
    )

    assert [r.status_code for r in (reauth, added, verified, primary)] == [
        HTTPStatus.OK
    ] * 4
    session = client.get(SESSION_URL).json()
    assert session["data"]["user"]["email"] == "second@example.com"
    assert _login("second@example.com", PASSWORD).status_code == HTTPStatus.OK
