"""Emailed codes expire: verification after 10 minutes, password reset after 3
(docs/email.md#how-it-works).

Verifying the signup code signs the new account in, so the code is an
out-of-band authentication code, which ASVS 5.0 V6.5.5 caps at 10 minutes.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.test import Client

from core.tests.accounts import emailed_code
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.clock import Clock
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_URL = "/_allauth/app/v1/auth/password/reset"
LIFETIME = 10 * 60
RESET_LIFETIME = 3 * 60


def _verify_after(clock: Clock, seconds: int) -> ClientResponse:
    client = Client()
    token = client.post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": PASSWORD},
        content_type="application/json",
    ).json()["meta"]["session_token"]
    code = emailed_code()
    clock.advance(seconds)
    return client.post(
        VERIFY_URL,
        {"key": code},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )


def test_the_code_signs_the_account_in_until_ten_minutes(clock: Clock) -> None:
    response = _verify_after(clock, LIFETIME)

    assert response.status_code == HTTPStatus.OK
    assert response.json()["meta"]["is_authenticated"] is True


def test_the_code_is_refused_after_ten_minutes(clock: Clock) -> None:
    response = _verify_after(clock, LIFETIME + 1)

    # The pending verification flow has expired with its code: allauth's 409.
    assert response.status_code == HTTPStatus.CONFLICT


def _reset_after(clock: Clock, seconds: int) -> ClientResponse:
    verified_user("forgetful@example.com")
    client = Client()
    token = client.post(
        RESET_REQUEST_URL,
        {"email": "forgetful@example.com"},
        content_type="application/json",
    ).json()["meta"]["session_token"]
    code = emailed_code()
    clock.advance(seconds)
    return client.post(
        RESET_URL,
        {"key": code, "password": f"{PASSWORD}-changed"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )


def test_the_reset_code_works_until_three_minutes(clock: Clock) -> None:
    response = _reset_after(clock, RESET_LIFETIME)

    # 401: the reset worked and, as allauth does by default, logged nobody in.
    assert response.status_code == HTTPStatus.UNAUTHORIZED


def test_the_reset_code_is_refused_after_three_minutes(clock: Clock) -> None:
    response = _reset_after(clock, RESET_LIFETIME + 1)

    assert response.status_code == HTTPStatus.CONFLICT
