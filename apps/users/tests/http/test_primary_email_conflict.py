"""An address another account signed up with but never verified (docs/api.md)."""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client

from apps.users.models import User
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.clock import Clock

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
CLAIMED = "claimed@example.com"


def _code() -> str:
    match = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)$", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


# transaction=True: in production each statement commits on its own, which is how
# the 500 used to leave the primary flag moved.
@pytest.mark.django_db(transaction=True)
def test_a_primary_address_another_account_signs_in_with_is_refused_whole(
    clock: Clock,
) -> None:
    Client().post(
        SIGNUP_URL,
        {"email": CLAIMED, "password": PASSWORD},
        content_type="application/json",
    )
    owner = verified_user("owner@example.com")
    client = Client(headers={"X-Session-Token": log_in(owner)})
    client.post(REAUTH_URL, {"password": PASSWORD}, content_type="application/json")
    # allauth sends one email per address every 10 seconds.
    clock.advance(11)
    client.post(EMAIL_URL, {"email": CLAIMED}, content_type="application/json")
    verified = client.post(
        VERIFY_URL, {"key": _code()}, content_type="application/json"
    )
    assert verified.status_code == HTTPStatus.OK

    response = client.patch(
        EMAIL_URL, {"email": CLAIMED, "primary": True}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["errors"][0]["code"] == "email_taken"
    owner.refresh_from_db()
    assert owner.email == "owner@example.com"
    primary = EmailAddress.objects.get(user=owner, primary=True)
    assert primary.email == "owner@example.com"
    assert User.objects.filter(email=CLAIMED).exclude(pk=owner.pk).exists()
