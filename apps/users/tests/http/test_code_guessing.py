"""Emailed codes: three guesses, one use, and only in the session that asked.

A code is 8 letters from a 20-letter alphabet (20**8, about 2.6e10 values).
allauth ends the flow after the third wrong guess, so even the right code is
refused then, and a code that worked cannot work again. See
docs/auth/threat-model.md#codes.
"""

from __future__ import annotations

import re
from http import HTTPStatus

import pytest
from django.core import mail
from django.test import Client

from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_URL = "/_allauth/app/v1/auth/password/reset"
NEW_PASSWORD = f"{PASSWORD}-changed"
# Not a code allauth generates for these tests: its alphabet has no vowels.
WRONG_CODE = "AAAA-AAAA"
MAX_ATTEMPTS = 3


@pytest.fixture(autouse=True)
def no_email_limits(settings) -> None:
    settings.ACCOUNT_RATE_LIMITS = {
        **getattr(settings, "ACCOUNT_RATE_LIMITS", {}),
        "confirm_email": None,
        "reset_password": None,
    }


def _code() -> str:
    match = re.search(r"(?m)^([A-Z0-9]{4}-[A-Z0-9]{4})$", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


def _reset_request(email: str) -> tuple[str, str]:
    response = Client().post(
        RESET_REQUEST_URL, {"email": email}, content_type="application/json"
    )
    return response.json()["meta"]["session_token"], _code()


def _reset(token: str, code: str) -> int:
    return (
        Client()
        .post(
            RESET_URL,
            {"key": code, "password": NEW_PASSWORD},
            content_type="application/json",
            HTTP_X_SESSION_TOKEN=token,
        )
        .status_code
    )


def test_the_third_wrong_verification_code_ends_the_flow() -> None:
    signup = Client().post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    token, code = signup.json()["meta"]["session_token"], _code()
    client = Client(headers={"X-Session-Token": token})

    guesses = [
        client.post(
            VERIFY_URL, {"key": WRONG_CODE}, content_type="application/json"
        ).status_code
        for _ in range(MAX_ATTEMPTS)
    ]
    right = client.post(VERIFY_URL, {"key": code}, content_type="application/json")

    assert guesses == [HTTPStatus.BAD_REQUEST] * MAX_ATTEMPTS
    assert right.status_code == HTTPStatus.CONFLICT


def test_the_third_wrong_reset_code_ends_the_flow() -> None:
    verified_user("forgetful@example.com")
    token, code = _reset_request("forgetful@example.com")

    guesses = [_reset(token, WRONG_CODE) for _ in range(MAX_ATTEMPTS)]

    assert guesses == [HTTPStatus.BAD_REQUEST] * MAX_ATTEMPTS
    assert _reset(token, code) == HTTPStatus.CONFLICT


def test_a_reset_code_works_once() -> None:
    verified_user("forgetful@example.com")
    token, code = _reset_request("forgetful@example.com")

    # 401: the reset worked and, as allauth does by default, logged nobody in.
    assert _reset(token, code) == HTTPStatus.UNAUTHORIZED
    assert _reset(token, code) == HTTPStatus.CONFLICT


def test_a_reset_code_works_only_in_the_session_that_asked_for_it() -> None:
    verified_user("forgetful@example.com")
    _, first_code = _reset_request("forgetful@example.com")
    second_token, _ = _reset_request("forgetful@example.com")

    assert _reset(second_token, first_code) == HTTPStatus.BAD_REQUEST
