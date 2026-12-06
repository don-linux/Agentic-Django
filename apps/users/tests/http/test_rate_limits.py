"""Per-address caps on allauth's email-sending rate limits (cost and abuse)."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.core import mail

from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
# The per-key hourly limit the test sets for reset_password.
RESETS_PER_HOUR = 2


@pytest.mark.django_db
def test_hourly_cap_stops_reset_emails_to_one_address(
    settings: Settings, client: Client
) -> None:
    # A new dict, not an in-place change: allauth reads the setting per request.
    settings.ACCOUNT_RATE_LIMITS = {
        "reset_password": f"100/m/ip,100/m/key,{RESETS_PER_HOUR}/h/key"
    }
    user = UserFactory.create()

    responses = [
        client.post(
            RESET_REQUEST_URL, {"email": user.email}, content_type="application/json"
        )
        for _ in range(3)
    ]

    assert [r.status_code for r in responses] == [
        HTTPStatus.UNAUTHORIZED,  # pending password_reset_by_code flow
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.TOO_MANY_REQUESTS,
    ]
    assert len(mail.outbox) == RESETS_PER_HOUR
