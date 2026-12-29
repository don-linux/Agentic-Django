"""
The admin's session list: searchable and read-only.

See docs/security.md#session-list.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.usersessions.models import UserSession
from django.urls import reverse

from core.tests.accounts import log_in
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:usersessions_usersession_changelist"


def _row(email: str) -> UserSession:
    return UserSession.objects.get(user__email=email)


@pytest.mark.parametrize(
    ("term", "listed"),
    [
        # The start of an email address, as in the user list.
        ("listed-", {b"listed-search@example.com"}),
        ("search@example.com", set()),
        # A whole IP address.
        ("127.0.0.1", {b"listed-search@example.com", b"other-search@example.com"}),
        ("127.0.0", set()),
    ],
)
def test_a_search_finds_the_sessions(
    admin_client: Client, term: str, listed: set[bytes]
) -> None:
    emails = {b"listed-search@example.com", b"other-search@example.com"}
    for email in emails:
        log_in(verified_user(email.decode()))

    found = admin_client.get(reverse(CHANGELIST), {"q": term})

    assert found.status_code == HTTPStatus.OK
    assert {email for email in emails if email in found.content} == listed


def test_a_session_is_read_only_in_the_admin(admin_client: Client) -> None:
    user = verified_user("readonly@example.com")
    log_in(user)
    row = _row(user.email)

    added = admin_client.get(reverse("admin:usersessions_usersession_add"))
    shown = admin_client.post(
        reverse("admin:usersessions_usersession_change", args=[row.pk]),
        {"ip": "10.0.0.1", "user_agent": "changed"},
    )
    deleted = admin_client.post(
        reverse("admin:usersessions_usersession_delete", args=[row.pk]),
        {"post": "yes"},
    )

    assert added.status_code == HTTPStatus.FORBIDDEN
    row.refresh_from_db()
    assert shown.status_code == HTTPStatus.FORBIDDEN
    assert row.user_agent != "changed"
    assert deleted.status_code == HTTPStatus.FORBIDDEN
