"""
An address another account signed up with but never verified.

Once its owner verifies it, an unused account that only claimed it is
anonymized; an account that was used keeps it, and making it primary elsewhere
is refused. See docs/auth/threat-model.md#squatted-addresses and docs/api.md.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.db import IntegrityError
from django.db.models.signals import pre_save
from django.test import Client

from apps.users.models import User
from apps.users.services import anonymized_email
from core.tests.accounts import SECURITY_LOGGER
from core.tests.accounts import emailed_code
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.clock import Clock
    from core.tests.responses import ClientResponse

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
CLAIMED = "claimed@example.com"
OWNER = "owner@example.com"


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
        VERIFY_URL, {"key": emailed_code()}, content_type="application/json"
    )
    assert verified.status_code == HTTPStatus.OK, verified.content
    return client


def _make_primary(client: Client, email: str) -> ClientResponse:
    return client.patch(
        EMAIL_URL, {"email": email, "primary": True}, content_type="application/json"
    )


@pytest.mark.django_db(transaction=True)
def test_an_unused_account_that_claimed_the_address_is_anonymized(
    clock: Clock, security_events: pytest.LogCaptureFixture
) -> None:
    squatter = _sign_up_without_verifying(CLAIMED)

    client = _owner_verifies(clock, CLAIMED)

    squatter.refresh_from_db()
    assert squatter.email == anonymized_email(user=squatter)
    assert not squatter.is_active
    assert not EmailAddress.objects.filter(user=squatter).exists()
    events = [
        (r.__dict__["security_event"], r.__dict__["user_id"])
        for r in security_events.records
        if r.name == SECURITY_LOGGER
    ]
    assert ("unverified_account_anonymized", str(squatter.public_id)) in events
    # The address is free: the owner can sign in with it.
    assert _make_primary(client, CLAIMED).status_code == HTTPStatus.OK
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

    response = _make_primary(client, CLAIMED)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert [(e["param"], e["code"]) for e in response.json()["errors"]] == [
        ("email", "email_taken")
    ]
    owner = User.objects.get(email=OWNER)
    primary = EmailAddress.objects.get(user=owner, primary=True)
    assert primary.email == OWNER
    claimant.refresh_from_db()
    assert claimant.email == CLAIMED
    assert claimant.is_active


def _refuse_the_claimed_address(instance: User, **_kwargs: object) -> None:
    if instance.email == CLAIMED:
        msg = "another constraint"
        raise IntegrityError(msg)


@pytest.mark.django_db(transaction=True)
def test_an_integrity_error_of_another_constraint_is_not_answered_as_email_taken(
    clock: Clock,
) -> None:
    # Only a violation of User.email's unique constraints means the address is
    # taken; any other error stays a 500 instead of a misleading 400.
    client = _owner_verifies(clock, CLAIMED)
    client.raise_request_exception = False
    pre_save.connect(_refuse_the_claimed_address, sender=User)
    try:
        response = _make_primary(client, CLAIMED)
    finally:
        pre_save.disconnect(_refuse_the_claimed_address, sender=User)

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    owner = User.objects.get(email=OWNER)
    assert EmailAddress.objects.get(user=owner, primary=True).email == OWNER
