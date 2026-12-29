"""Deleting one's own account, as the App Store and Google Play require."""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from core.tests.accounts import SECURITY_LOGGER
from core.tests.accounts import log_in
from core.tests.accounts import post_login
from core.tests.accounts import session_token
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from apps.users.models import User
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/users/me/"
DELETE_URL = f"{ME_URL}delete-account/"
BROWSER_LOGIN_URL = "/_allauth/browser/v1/auth/login"
EMAIL = "leaver@example.com"


def _delete(client: Client, password: str = PASSWORD) -> ClientResponse:
    return client.post(
        DELETE_URL, {"password": password}, content_type="application/json"
    )


def test_the_password_erases_the_account_and_ends_every_session(
    caplog: pytest.LogCaptureFixture,
) -> None:
    phone = Client(headers={"X-Session-Token": session_token(EMAIL, name="Ada")})
    user = EmailAddress.objects.get(email=EMAIL).user
    laptop = Client(headers={"X-Session-Token": log_in(user)})

    with caplog.at_level(logging.INFO, logger=SECURITY_LOGGER):
        response = _delete(phone)

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert response.content == b""
    user.refresh_from_db()
    assert (user.is_active, user.name) == (False, "")
    assert EMAIL not in user.email
    assert not EmailAddress.objects.filter(user=user).exists()
    assert phone.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    assert laptop.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    assert post_login(EMAIL, PASSWORD).status_code == HTTPStatus.BAD_REQUEST
    assert f"account_deleted for user {user.public_id}" in caplog.text


def test_a_browser_loses_its_cookie_too() -> None:
    verified_user(EMAIL)
    browser = Client()
    login = browser.post(
        BROWSER_LOGIN_URL,
        {"email": EMAIL, "password": PASSWORD},
        content_type="application/json",
    )
    assert login.status_code == HTTPStatus.OK

    response = _delete(browser)

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert browser.cookies["sessionid"].value == ""
    assert browser.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED


def test_the_password_is_stripped_as_at_login(user_client: Client) -> None:
    response = _delete(user_client, f"  {PASSWORD}\n")

    assert response.status_code == HTTPStatus.NO_CONTENT


def test_another_users_cookie_next_to_the_token_stays_signed_in() -> None:
    verified_user("other@example.com")
    client = Client()
    client.post(
        BROWSER_LOGIN_URL,
        {"email": "other@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    token = session_token(EMAIL)

    response = client.post(
        DELETE_URL,
        {"password": PASSWORD},
        content_type="application/json",
        headers={"X-Session-Token": token},
    )

    assert response.status_code == HTTPStatus.NO_CONTENT
    assert client.get(ME_URL).status_code == HTTPStatus.OK


def test_a_wrong_password_changes_nothing(user: User, user_client: Client) -> None:
    response = _delete(user_client, "not-the-password")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["errors"] == [
        {
            "type": "incorrect_password",
            "loc": ["password"],
            "msg": "The password is incorrect.",
        }
    ]
    user.refresh_from_db()
    assert user.is_active
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK


def test_guessing_the_password_is_limited(user: User, user_client: Client) -> None:
    # A stolen session must not be a way to try passwords.
    for _ in range(5):
        _delete(user_client, "not-the-password")

    response = _delete(user_client)

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["errors"][0]["type"] == "too_many_login_attempts"
    user.refresh_from_db()
    assert user.is_active


def test_a_staff_account_is_refused() -> None:
    client = Client(headers={"X-Session-Token": session_token(EMAIL, is_staff=True)})

    response = _delete(client)

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json()["code"] == "staff_account"
    assert client.get(ME_URL).status_code == HTTPStatus.OK


def test_an_anonymous_request_is_a_401(client: Client) -> None:
    assert _delete(client).status_code == HTTPStatus.UNAUTHORIZED
