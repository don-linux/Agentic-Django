"""An emailed verification code works for 10 minutes (docs/email.md#how-it-works).

Verifying the signup code signs the new account in, so the code is an
out-of-band authentication code, which ASVS 5.0 V6.5.5 caps at 10 minutes.
"""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.core import mail
from django.test import Client

from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.clock import Clock
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
LIFETIME = 10 * 60


def _verify_after(clock: Clock, seconds: int) -> ClientResponse:
    client = Client()
    token = client.post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": PASSWORD},
        content_type="application/json",
    ).json()["meta"]["session_token"]
    match = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)$", str(mail.outbox[-1].body))
    assert match is not None
    clock.advance(seconds)
    return client.post(
        VERIFY_URL,
        {"key": match.group(1)},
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
