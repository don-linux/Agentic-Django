"""Logging in and signing up over HTTP: what is refused, and with which answer."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any
from unittest import mock

import pytest
from django.contrib.auth.hashers import get_hasher
from django.test import Client

from apps.users.services import user_deactivate
from apps.users.services import user_reactivate
from core.tests.accounts import log_in
from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings


pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
ME_URL = "/api/v1/users/me/"
# allauth's default login_failed limit: 5 attempts per 5 minutes per address.
LOGIN_FAILURES_ALLOWED = 5


def _password_login(email: str, password: str) -> dict[str, Any]:
    response = post_login(email, password)
    return {"status": response.status_code, "body": response.json()}


def test_login_rejects_a_wrong_password_without_enumeration() -> None:
    user = verified_user("known@example.com")

    wrong = post_login(user.email, "Wrong-Password-1")
    unknown = post_login("missing@example.com", "Wrong-Password-1")

    assert wrong.status_code == unknown.status_code == HTTPStatus.BAD_REQUEST
    assert wrong.json()["errors"] == unknown.json()["errors"]
    assert all(
        error["code"] == "email_password_mismatch" for error in wrong.json()["errors"]
    )


@pytest.mark.parametrize("email", ["known@example.com", "nobody@example.com"])
def test_a_failed_login_costs_one_password_hash(email: str) -> None:
    # Argon2 is slow on purpose, for the server too, and an address without an
    # account costs the same, so the time does not tell them apart.
    verified_user("known@example.com")
    hasher = type(get_hasher())

    with mock.patch.object(
        hasher, "encode", autospec=True, side_effect=hasher.encode
    ) as encode:
        post_login(email, "a wrong password")

    assert encode.call_count == 1


def test_a_deactivated_account_answers_its_password_like_a_wrong_one() -> None:
    # OWASP's authentication guidance: one answer whether the password is wrong
    # or the account is disabled, so the password of a deactivated account
    # cannot be tested (docs/auth/threat-model.md, T6).
    user = verified_user("deactivated-login@example.com")
    user_deactivate(user=user)

    right = _password_login(user.email, PASSWORD)
    wrong = _password_login(user.email, f"{PASSWORD}-wrong")

    assert right == wrong
    assert right["status"] == HTTPStatus.BAD_REQUEST
    assert right["body"]["errors"][0]["code"] == "email_password_mismatch"

    user_reactivate(user=user)
    allowed = post_login(user.email, PASSWORD)
    assert allowed.status_code == HTTPStatus.OK
    assert allowed.json()["meta"]["is_authenticated"] is True


def test_a_deactivated_accounts_password_counts_as_a_failed_login() -> None:
    # allauth hands back the failed-login allowance for a matching password; a
    # deactivated account's must count like a wrong one, or the attempt the
    # limit does not count would tell which password matched.
    user = verified_user("deactivated-limit@example.com")
    user_deactivate(user=user)

    for _ in range(LOGIN_FAILURES_ALLOWED):
        _password_login(user.email, PASSWORD)
    refused = _password_login(user.email, PASSWORD)

    assert refused["body"]["errors"][0]["code"] == "too_many_login_attempts"


def test_inactive_users_session_token_is_rejected() -> None:
    user = verified_user("leftover-token@example.com")
    token = log_in(user)
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {
        "code": "not_authenticated",
        "detail": "Unauthorized",
    }


def test_headless_signup_is_rate_limited(settings: Settings) -> None:
    # The project's signup view replaces allauth's: it must keep its limit.
    settings.ACCOUNT_RATE_LIMITS = {"signup": "1/m/ip"}
    client = Client()

    first, second = [
        client.post(
            SIGNUP_URL,
            {"email": email, "password": PASSWORD},
            content_type="application/json",
        )
        for email in ("rate1@example.com", "rate2@example.com")
    ]

    assert first.status_code == HTTPStatus.UNAUTHORIZED
    assert second.status_code == HTTPStatus.TOO_MANY_REQUESTS
