"""
A code asked for before an account was erased does nothing after it.

allauth ties each code to the password hash, which user_anonymize replaces.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from apps.users.models import User
from apps.users.services import user_anonymize
from core.tests.accounts import emailed_code
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/app/v1/auth"
EMAIL = "erased@example.com"


def _started(path: str, body: dict[str, str]) -> Client:
    """Start a flow that emails a code; the client that may finish it."""
    started = Client().post(f"{AUTH}/{path}", body, content_type="application/json")
    return Client(headers={"X-Session-Token": started.json()["meta"]["session_token"]})


def test_a_signup_code_does_not_bring_the_address_back() -> None:
    client = _started("signup", {"email": EMAIL, "password": PASSWORD})
    user_anonymize(user=User.objects.get(email=EMAIL))

    response = client.post(
        f"{AUTH}/email/verify",
        {"key": emailed_code()},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.CONFLICT
    assert not EmailAddress.objects.exists()


def test_a_reset_code_does_not_set_a_password() -> None:
    user = verified_user(EMAIL)
    client = _started("password/request", {"email": EMAIL})
    user_anonymize(user=user)

    response = client.post(
        f"{AUTH}/password/reset",
        {"key": emailed_code(), "password": f"{PASSWORD}-new"},
        content_type="application/json",
    )

    user.refresh_from_db()
    assert response.status_code == HTTPStatus.CONFLICT
    assert not user.has_usable_password()
