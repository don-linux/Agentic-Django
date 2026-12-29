"""
A code asked for before staff erased, deactivated or corrected an account does nothing.

allauth ties each code to the password hash, which only user_anonymize replaces.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client

from apps.users.models import User
from apps.users.services import user_anonymize
from apps.users.services import user_deactivate
from apps.users.services import user_primary_email_sync
from core.tests.accounts import emailed_code
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/app/v1/auth"
EMAIL = "erased@example.com"


def _started(path: str, body: dict[str, str]) -> Client:
    """Start a flow that emails a code; the client that may finish it."""
    started = Client().post(f"{AUTH}/{path}", body, content_type="application/json")
    return Client(headers={"X-Session-Token": started.json()["meta"]["session_token"]})


def _verify(client: Client) -> int:
    response = client.post(
        f"{AUTH}/email/verify",
        {"key": emailed_code()},
        content_type="application/json",
    )
    return response.status_code


def test_a_signup_code_does_not_bring_the_address_back() -> None:
    client = _started("signup", {"email": EMAIL, "password": PASSWORD})
    user_anonymize(user=User.objects.get(email=EMAIL))

    assert _verify(client) == HTTPStatus.CONFLICT
    assert not EmailAddress.objects.exists()


def test_a_signup_code_does_not_verify_a_deactivated_account() -> None:
    client = _started("signup", {"email": EMAIL, "password": PASSWORD})
    user_deactivate(user=User.objects.get(email=EMAIL))

    assert _verify(client) == HTTPStatus.FORBIDDEN
    assert not EmailAddress.objects.filter(verified=True).exists()


def test_a_signup_code_does_not_verify_an_address_that_staff_corrected() -> None:
    client = _started("signup", {"email": EMAIL, "password": PASSWORD})
    user = User.objects.get(email=EMAIL)
    user.email = "corrected@example.com"
    user.save()
    user_primary_email_sync(user=user)

    assert _verify(client) == HTTPStatus.FORBIDDEN
    assert [address.email for address in EmailAddress.objects.all()] == [user.email]


@pytest.mark.parametrize(
    ("ended_by", "status"),
    [
        (user_anonymize, HTTPStatus.CONFLICT),
        (user_deactivate, HTTPStatus.FORBIDDEN),
    ],
)
def test_a_reset_code_does_not_set_a_password(
    ended_by: Callable[..., User], status: HTTPStatus
) -> None:
    user = verified_user(EMAIL)
    client = _started("password/request", {"email": EMAIL})
    ended_by(user=user)

    response = client.post(
        f"{AUTH}/password/reset",
        {"key": emailed_code(), "password": f"{PASSWORD}-new"},
        content_type="application/json",
    )

    user.refresh_from_db()
    assert response.status_code == status
    assert not user.check_password(f"{PASSWORD}-new")
