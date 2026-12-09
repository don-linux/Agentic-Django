"""Which accounts that claimed a verified address are anonymized (services)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.utils import timezone

from apps.users.services import email_release_unverified_claims
from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from apps.users.models import User

pytestmark = pytest.mark.django_db

CLAIMED = "claimed@example.com"


def _claimant(**fields: object) -> User:
    """An account that signed up with CLAIMED and never verified it."""
    user = UserFactory.create(email=CLAIMED, **fields)
    EmailAddress.objects.create(user=user, email=CLAIMED, primary=True, verified=False)
    return user


@pytest.mark.parametrize(
    "fields",
    [
        {"is_staff": True},
        {"is_superuser": True},
        {"last_login": timezone.now()},
    ],
    ids=["staff", "superuser", "signed-in"],
)
def test_an_account_in_use_keeps_its_claim(fields: dict[str, object]) -> None:
    user = _claimant(**fields)

    anonymized = email_release_unverified_claims(email=CLAIMED)

    assert anonymized == []
    user.refresh_from_db()
    assert user.email == CLAIMED
    assert EmailAddress.objects.filter(user=user, email=CLAIMED).exists()


def test_an_account_with_a_verified_address_keeps_its_claim() -> None:
    user = _claimant()
    EmailAddress.objects.create(user=user, email="other@example.com", verified=True)

    assert email_release_unverified_claims(email=CLAIMED) == []
    user.refresh_from_db()
    assert user.email == CLAIMED


def test_the_claim_is_matched_whatever_the_case() -> None:
    user = _claimant()

    anonymized = email_release_unverified_claims(email=CLAIMED.upper())

    assert anonymized == [user]


def test_an_account_that_claimed_another_address_is_left_alone() -> None:
    user = _claimant()

    assert email_release_unverified_claims(email="someone@example.com") == []
    user.refresh_from_db()
    assert user.is_active
