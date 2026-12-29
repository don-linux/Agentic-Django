"""
The admin's email addresses: read-only, so User.email stays the primary
address, with an action that verifies an address as allauth would.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.contrib import messages
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:account_emailaddress_changelist"
CLAIMED = "claimed@example.com"


def _verify(client: Client, address: EmailAddress) -> list[tuple[int, str]]:
    """Run the action on `address`; the messages the admin shows after it."""
    response = client.post(
        reverse(CHANGELIST),
        {"action": "verify_addresses", "_selected_action": [address.pk]},
        follow=True,
    )
    return [(m.level, str(m)) for m in response.context["messages"]]


def test_the_primary_address_is_not_changed_here(admin_client: Client) -> None:
    user = verified_user("kept@example.com")
    address = EmailAddress.objects.get(user=user)

    changed = admin_client.post(
        reverse("admin:account_emailaddress_change", args=[address.pk]),
        {"user": user.pk, "email": "moved@example.com", "primary": "on"},
    )
    deleted = admin_client.post(
        reverse("admin:account_emailaddress_delete", args=[address.pk]),
        {"post": "yes"},
    )
    added = admin_client.get(reverse("admin:account_emailaddress_add"))

    assert (changed.status_code, deleted.status_code, added.status_code) == (
        HTTPStatus.FORBIDDEN,
        HTTPStatus.FORBIDDEN,
        HTTPStatus.FORBIDDEN,
    )
    user.refresh_from_db()
    assert user.email == "kept@example.com"
    assert EmailAddress.objects.get(user=user).email == "kept@example.com"


def test_an_address_another_account_verified_stays_unverified(
    admin_client: Client,
) -> None:
    verified_user(CLAIMED)
    other = UserFactory.create(email="other@example.com")
    address = EmailAddress.objects.create(user=other, email=CLAIMED, verified=False)

    shown = _verify(admin_client, address)

    address.refresh_from_db()
    assert not address.verified
    # Refused out loud, as allauth's own action does.
    assert shown == [
        (
            messages.ERROR,
            f"Not verified, another account verified it first: {CLAIMED}.",
        ),
        (messages.SUCCESS, "Verified 0 address(es)."),
    ]


def test_an_address_already_verified_is_not_confirmed_again(
    admin_client: Client,
) -> None:
    address = EmailAddress.objects.get(user=verified_user("done@example.com"))

    shown = _verify(admin_client, address)

    assert shown == [(messages.SUCCESS, "Verified 0 address(es).")]


def test_the_action_verifies_an_address(
    admin_client: Client, security_events: pytest.LogCaptureFixture
) -> None:
    owner = verified_user("owner@example.com")
    address = EmailAddress.objects.create(user=owner, email=CLAIMED, verified=False)

    shown = _verify(admin_client, address)

    address.refresh_from_db()
    assert shown == [(messages.SUCCESS, "Verified 1 address(es).")]
    assert address.verified
    entry = LogEntry.objects.get(object_id=str(owner.pk))
    assert entry.get_change_message() == "Verified an email address."
    # As when the owner confirms it with a code.
    assert "email_confirmed" in security_events.text


@pytest.mark.parametrize(("is_staff", "is_superuser"), [(True, False), (False, True)])
def test_only_a_superuser_verifies_an_address_of_staff(
    client: Client, *, is_staff: bool, is_superuser: bool
) -> None:
    staff = UserFactory.create(email="support@example.com", is_staff=True)
    staff.user_permissions.add(
        *Permission.objects.filter(
            content_type__app_label="account", codename__endswith="_emailaddress"
        )
    )
    boss = verified_user(
        "boss@example.com", is_staff=is_staff, is_superuser=is_superuser
    )
    address = EmailAddress.objects.create(user=boss, email=CLAIMED, verified=False)
    client.force_login(staff)

    shown = _verify(client, address)

    address.refresh_from_db()
    assert not address.verified
    assert shown[0] == (
        messages.WARNING,
        "Skipped any staff address: only a superuser can verify them.",
    )


def test_staff_who_may_only_view_cannot_verify(client: Client) -> None:
    staff = UserFactory.create(email="viewer@example.com", is_staff=True)
    staff.user_permissions.add(
        Permission.objects.get(
            content_type__app_label="account", codename="view_emailaddress"
        )
    )
    user = UserFactory.create(email="unverified@example.com")
    address = EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=False
    )
    client.force_login(staff)

    _verify(client, address)

    address.refresh_from_db()
    assert not address.verified


@pytest.mark.parametrize(
    ("term", "found"),
    [
        # A whole address, any case.
        ("Second@Example.com", True),
        ("second@", False),
        # The start of the owner's sign-in address.
        ("first-", True),
        ("search@example.com", False),
    ],
)
def test_a_search_finds_the_address(
    admin_client: Client, term: str, *, found: bool
) -> None:
    user = verified_user("first-search@example.com")
    EmailAddress.objects.create(user=user, email="second@example.com")

    listed = admin_client.get(reverse(CHANGELIST), {"q": term})

    assert listed.status_code == HTTPStatus.OK
    assert (b"second@example.com" in listed.content) is found
