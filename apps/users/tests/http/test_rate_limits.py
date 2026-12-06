"""Per-address hourly caps on allauth's email-sending rate limits (cost and abuse).

allauth's own per-minute limits reset every minute, so each test moves a fake
clock forward between requests: only the template's hourly caps can stop them.
"""

from __future__ import annotations

import time
from http import HTTPStatus
from typing import TYPE_CHECKING
from unittest import mock

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client

from apps.users.tests.factories import UserFactory
from core.tests.accounts import LOGIN_URL
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from collections.abc import Iterator

RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
# config/settings/base.py ACCOUNT_RATE_LIMITS.
RESETS_PER_HOUR = 20
RESETS_PER_MINUTE = 5
VERIFICATIONS_PER_HOUR = 10
SECONDS_BETWEEN_VERIFICATIONS = 10


class Clock:
    """The time.time() allauth's rate limits and the local-memory cache read."""

    def __init__(self) -> None:
        self.now = time.time()

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> Iterator[Clock]:
    fake = Clock()
    with mock.patch("time.time", side_effect=lambda: fake.now):
        yield fake


@pytest.mark.django_db
def test_hourly_cap_stops_reset_emails_to_one_address(clock: Clock) -> None:
    user = UserFactory.create()
    statuses = []
    for sent in range(RESETS_PER_HOUR + 1):
        if sent and sent % RESETS_PER_MINUTE == 0:
            clock.advance(61)
        response = Client().post(
            RESET_REQUEST_URL, {"email": user.email}, content_type="application/json"
        )
        statuses.append(response.status_code)

    # 401: a pending password_reset_by_code flow, one email each.
    assert statuses == [HTTPStatus.UNAUTHORIZED] * RESETS_PER_HOUR + [
        HTTPStatus.TOO_MANY_REQUESTS
    ]
    assert len(mail.outbox) == RESETS_PER_HOUR


@pytest.mark.django_db
def test_hourly_cap_stops_verification_emails_to_one_address(clock: Clock) -> None:
    user = UserFactory.create(password=PASSWORD)
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=False
    )
    responses = []
    for _ in range(VERIFICATIONS_PER_HOUR + 1):
        clock.advance(SECONDS_BETWEEN_VERIFICATIONS + 1)
        response = Client().post(
            LOGIN_URL,
            {"email": user.email, "password": PASSWORD},
            content_type="application/json",
        )
        responses.append(response)

    # 401: a pending verify_email flow, one code email each. Then allauth's
    # login form refuses: it cannot send the code the flow would wait for.
    assert [r.status_code for r in responses] == [
        HTTPStatus.UNAUTHORIZED
    ] * VERIFICATIONS_PER_HOUR + [HTTPStatus.BAD_REQUEST]
    assert responses[-1].json()["errors"][0]["code"] == "too_many_login_attempts"
    assert len(mail.outbox) == VERIFICATIONS_PER_HOUR
