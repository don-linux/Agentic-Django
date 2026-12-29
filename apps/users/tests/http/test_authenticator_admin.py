"""
The admin's authenticators: read-only, without the raw secret, and only a
superuser deletes a row.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.mfa.models import Authenticator
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:mfa_authenticator_changelist"
SECRET = "JBSWY3DPEHPK3PXP"


def _authenticator(email: str) -> Authenticator:
    user = verified_user(email)
    return Authenticator.objects.create(
        user=user,
        type=Authenticator.Type.TOTP,
        data={"secret": SECRET},
    )


def test_an_authenticator_page_never_shows_the_raw_secret(
    admin_client: Client,
) -> None:
    row = _authenticator("listed-mfa@example.com")

    listed = admin_client.get(reverse(CHANGELIST))
    shown = admin_client.get(
        reverse("admin:mfa_authenticator_change", args=[row.pk]),
    )

    assert listed.status_code == HTTPStatus.OK
    assert shown.status_code == HTTPStatus.OK
    assert row.user.email.encode() in listed.content
    assert SECRET.encode() not in listed.content
    assert SECRET.encode() not in shown.content
    assert b'name="data"' not in shown.content


def test_an_authenticator_is_not_added_or_changed_in_the_admin(
    admin_client: Client,
) -> None:
    row = _authenticator("readonly-mfa@example.com")

    added = admin_client.get(reverse("admin:mfa_authenticator_add"))
    changed = admin_client.post(
        reverse("admin:mfa_authenticator_change", args=[row.pk]),
        {"type": Authenticator.Type.RECOVERY_CODES, "data": '{"secret": "changed"}'},
    )

    assert added.status_code == HTTPStatus.FORBIDDEN
    row.refresh_from_db()
    assert changed.status_code == HTTPStatus.FORBIDDEN
    assert row.type == Authenticator.Type.TOTP
    assert row.data == {"secret": SECRET}


def test_only_a_superuser_deletes_an_authenticator(client: Client) -> None:
    row = _authenticator("kept-mfa@example.com")
    staff = UserFactory.create(
        email="staff-mfa@example.com", is_staff=True, is_superuser=False
    )
    staff.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="mfa")
    )
    client.force_login(staff)

    refused = client.post(
        reverse("admin:mfa_authenticator_delete", args=[row.pk]),
        {"post": "yes"},
    )

    assert refused.status_code == HTTPStatus.FORBIDDEN
    assert Authenticator.objects.filter(pk=row.pk).exists()


def test_a_superuser_deletes_an_authenticator(admin_client: Client) -> None:
    row = _authenticator("deleted-mfa@example.com")

    response = admin_client.post(
        reverse("admin:mfa_authenticator_delete", args=[row.pk]),
        {"post": "yes"},
    )

    assert response.status_code == HTTPStatus.FOUND
    assert not Authenticator.objects.filter(pk=row.pk).exists()


@pytest.mark.parametrize(
    ("term", "found"),
    # The start of the owner's address, as in the user list.
    [("first-", True), ("search@example.com", False)],
)
def test_a_search_finds_the_authenticators_by_owner(
    admin_client: Client, term: str, *, found: bool
) -> None:
    _authenticator("first-search@example.com")
    _authenticator("other-mfa@example.com")

    listed = admin_client.get(reverse(CHANGELIST), {"q": term})

    assert listed.status_code == HTTPStatus.OK
    assert (b"first-search@example.com" in listed.content) is found
    assert b"other-mfa@example.com" not in listed.content
