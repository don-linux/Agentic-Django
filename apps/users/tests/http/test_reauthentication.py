"""Changing the account's emails asks for the password again (reauthentication)."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from core.tests.accounts import log_in
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

EMAIL_URL = "/_allauth/app/v1/account/email"


def _logged_in(email: str) -> Client:
    return Client(headers={"X-Session-Token": log_in(verified_user(email))})


def _flow_ids(response: ClientResponse) -> set[str]:
    return {flow["id"] for flow in response.json()["data"]["flows"]}


def test_adding_an_email_right_after_login_needs_reauthentication() -> None:
    client = _logged_in("reauth-add@example.com")

    response = client.post(
        EMAIL_URL,
        {"email": "attacker@example.com"},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert "reauthenticate" in _flow_ids(response)
    # Not by an emailed code: the template ships no login-code email
    # (docs/security.md#reauthentication).
    assert "reauthenticate_by_code" not in _flow_ids(response)
    assert not EmailAddress.objects.filter(email="attacker@example.com").exists()


def test_promoting_an_email_needs_reauthentication() -> None:
    client = _logged_in("reauth-primary@example.com")
    user = EmailAddress.objects.get(email="reauth-primary@example.com").user
    EmailAddress.objects.create(
        user=user, email="second@example.com", primary=False, verified=True
    )

    response = client.patch(
        EMAIL_URL,
        {"email": "second@example.com", "primary": True},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    user.refresh_from_db()
    assert user.email == "reauth-primary@example.com"
