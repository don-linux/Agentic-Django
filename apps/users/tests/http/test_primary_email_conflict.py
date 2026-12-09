"""
An address another account signed up with but never verified.

Once its owner verifies it, an unused account that only claimed it is
anonymized; an account that was used keeps it, and making it primary elsewhere
is refused. See docs/auth/threat-model.md#squatted-addresses and docs/api.md.
"""

from __future__ import annotations

import logging
import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import Client

from apps.users.models import User
from apps.users.services import anonymized_email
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
OWNER = "owner@example.com"


def _code() -> str:
    match = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)$", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


def _sign_up_without_verifying(email: str) -> User:
    Client().post(
        SIGNUP_URL,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    return User.objects.get(email=email)


def _owner_verifies(clock: Clock, email: str) -> Client:
    """The owner of `email` adds it to their own account and verifies it."""
    owner = verified_user(OWNER)
    client = Client(headers={"X-Session-Token": log_in(owner)})
    client.post(REAUTH_URL, {"password": PASSWORD}, content_type="application/json")
    # allauth sends one email per address every 10 seconds.
    clock.advance(11)
    client.post(EMAIL_URL, {"email": email}, content_type="application/json")
    verified = client.post(
        VERIFY_URL, {"key": _code()}, content_type="application/json"
    )
    assert verified.status_code == HTTPStatus.OK, verified.content
    return client


def _make_primary(client: Client, email: str) -> int:
    response = client.patch(
        EMAIL_URL, {"email": email, "primary": True}, content_type="application/json"
    )
    return response.status_code


@pytest.mark.django_db(transaction=True)
def test_an_unused_account_that_claimed_the_address_is_anonymized(
    clock: Clock, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="apps.users.security")
    squatter = _sign_up_without_verifying(CLAIMED)

    client = _owner_verifies(clock, CLAIMED)

    squatter.refresh_from_db()
    assert squatter.email == anonymized_email(user=squatter)
    assert not squatter.is_active
    assert not EmailAddress.objects.filter(user=squatter).exists()
    events = [
        (r.__dict__["security_event"], r.__dict__["user_id"])
        for r in caplog.records
        if r.name == "apps.users.security"
    ]
    assert ("unverified_account_anonymized", str(squatter.public_id)) in events
    # The address is free: the owner can sign in with it.
    assert _make_primary(client, CLAIMED) == HTTPStatus.OK
    assert User.objects.get(email=CLAIMED).email == CLAIMED
    assert User.objects.get(email=CLAIMED) != squatter


# transaction=True: in production each statement commits on its own, which is how
# the 500 used to leave the primary flag moved.
@pytest.mark.django_db(transaction=True)
def test_a_primary_address_an_account_in_use_signs_in_with_is_refused_whole(
    clock: Clock,
) -> None:
    # An operator made the account staff: it is in use, so it keeps the address.
    claimant = _sign_up_without_verifying(CLAIMED)
    User.objects.filter(pk=claimant.pk).update(is_staff=True)
    client = _owner_verifies(clock, CLAIMED)

    status = _make_primary(client, CLAIMED)

    assert status == HTTPStatus.BAD_REQUEST
    owner = User.objects.get(email=OWNER)
    primary = EmailAddress.objects.get(user=owner, primary=True)
    assert primary.email == OWNER
    claimant.refresh_from_db()
    assert claimant.email == CLAIMED
    assert claimant.is_active
