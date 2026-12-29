"""A reset takes an account back, and an address cannot be taken from another.

See docs/auth/threat-model.md#email-change.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client

from core.tests.accounts import emailed_code
from core.tests.accounts import log_in
from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_URL = "/_allauth/app/v1/auth/password/reset"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
ME_URL = "/api/v1/users/me/"
NEW_PASSWORD = f"{PASSWORD}-changed"
# Not a code allauth generates: its alphabet has no vowels.
WRONG_CODE = "AAAA-AAAA"


def test_a_reset_ends_every_session_and_the_new_password_logs_in() -> None:
    user = verified_user("owner@example.com")
    stolen, own = log_in(user), log_in(user)
    requested = Client().post(
        RESET_REQUEST_URL,
        {"email": "Owner@Example.com"},
        content_type="application/json",
    )

    reset = Client().post(
        RESET_URL,
        {"key": emailed_code(), "password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=requested.json()["meta"]["session_token"],
    )

    # allauth does not log in after a reset (ACCOUNT_LOGIN_ON_PASSWORD_RESET).
    assert reset.status_code == HTTPStatus.UNAUTHORIZED, reset.content
    for token in (stolen, own):
        assert (
            Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code
            == HTTPStatus.UNAUTHORIZED
        )
    assert post_login(user.email, NEW_PASSWORD).status_code == HTTPStatus.OK


def test_an_address_another_account_verified_stays_with_that_account() -> None:
    owner = verified_user("owner@example.com")
    client = Client(headers={"X-Session-Token": log_in(verified_user("x@example.com"))})
    client.post(REAUTH_URL, {"password": PASSWORD}, content_type="application/json")
    mail.outbox.clear()

    added = client.post(
        EMAIL_URL, {"email": "owner@example.com"}, content_type="application/json"
    )
    guessed = client.post(
        VERIFY_URL, {"key": WRONG_CODE}, content_type="application/json"
    )

    # Enumeration prevention: the same answer as for a free address, and the
    # code goes to the address, which only its owner reads.
    assert added.status_code == HTTPStatus.OK, added.content
    assert [m.to for m in mail.outbox] == [["owner@example.com"]]
    assert guessed.status_code == HTTPStatus.BAD_REQUEST
    assert list(
        EmailAddress.objects.filter(email="owner@example.com").values_list(
            "user_id", "verified"
        )
    ) == [(owner.pk, True)]
