"""An address longer than SMTP delivers is refused, not saved cut short.

allauth saves an address cut to its column (254 characters), so an account and
its code went to an address nobody typed. See apps.users.adapters.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.core import mail
from django.test import Client

from apps.users.models import User
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
EMAIL_URL = "/_allauth/app/v1/account/email"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
# The longest address SMTP delivers (RFC 5321, 4.5.3.1.3) and the column's length.
LONGEST = 254
DOMAIN = "@example.com"


def _address(length: int) -> str:
    return "a" * (length - len(DOMAIN)) + DOMAIN


def test_signup_refuses_an_address_longer_than_smtp_delivers() -> None:
    response = Client().post(
        SIGNUP_URL,
        {"email": _address(LONGEST + 1), "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    error = response.json()["errors"][0]
    assert (error["code"], error["param"]) == ("max_length", "email")
    assert not User.objects.exists()
    assert mail.outbox == []


def test_signup_keeps_the_longest_address_whole() -> None:
    address = _address(LONGEST)

    response = Client().post(
        SIGNUP_URL,
        {"email": address, "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert User.objects.get().email == address
    assert mail.outbox[-1].to == [address]


def test_adding_an_address_longer_than_smtp_delivers_is_refused() -> None:
    user = verified_user("short@example.com")
    headers = {"X-Session-Token": log_in(user)}
    client = Client()
    client.post(
        REAUTH_URL,
        {"password": PASSWORD},
        content_type="application/json",
        headers=headers,
    )
    sent = len(mail.outbox)

    response = client.post(
        EMAIL_URL,
        {"email": _address(LONGEST + 1)},
        content_type="application/json",
        headers=headers,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["errors"][0]["code"] == "max_length"
    assert user.emailaddress_set.count() == 1
    assert len(mail.outbox) == sent
