"""
The admin's session list: searchable, read-only, and a delete ends the session.

See docs/security.md#session-list.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from allauth.usersessions.models import UserSession
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.accounts import log_in
from core.tests.accounts import verified_user

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/users/me/"
CHANGELIST = "admin:usersessions_usersession_changelist"


def _signed_in(token: str) -> bool:
    response = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)
    return response.status_code == HTTPStatus.OK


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


def test_deleting_a_session_ends_it(admin_client: Client) -> None:
    user = verified_user("deleted-one@example.com")
    token = log_in(user)
    row = _row(user.email)

    response = admin_client.post(
        reverse("admin:usersessions_usersession_delete", args=[row.pk]),
        {"post": "yes"},
    )

    assert response.status_code == HTTPStatus.FOUND
    assert not _signed_in(token)


def test_deleting_selected_sessions_ends_them(admin_client: Client) -> None:
    user = verified_user("deleted-many@example.com")
    token = log_in(user)
    kept = log_in(verified_user("kept@example.com"))

    admin_client.post(
        reverse(CHANGELIST),
        {
            "action": "delete_selected",
            "_selected_action": [_row(user.email).pk],
            "post": "yes",
        },
    )

    assert not _signed_in(token)
    assert _signed_in(kept)


def test_a_session_is_not_added_or_changed_in_the_admin(admin_client: Client) -> None:
    user = verified_user("readonly@example.com")
    log_in(user)
    row = _row(user.email)

    added = admin_client.get(reverse("admin:usersessions_usersession_add"))
    shown = admin_client.post(
        reverse("admin:usersessions_usersession_change", args=[row.pk]),
        {"ip": "10.0.0.1", "user_agent": "changed"},
    )

    assert added.status_code == HTTPStatus.FORBIDDEN
    row.refresh_from_db()
    assert shown.status_code == HTTPStatus.FORBIDDEN
    assert row.user_agent != "changed"


def test_only_a_superuser_ends_a_session_here(client: Client) -> None:
    boss = verified_user("boss-session@example.com", is_staff=True, is_superuser=True)
    token = log_in(boss)
    staff = UserFactory.create(
        email="staff-session@example.com", is_staff=True, is_superuser=False
    )
    staff.user_permissions.add(
        *Permission.objects.filter(content_type__app_label="usersessions")
    )
    client.force_login(staff)

    response = client.post(
        reverse("admin:usersessions_usersession_delete", args=[_row(boss.email).pk]),
        {"post": "yes"},
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert _signed_in(token)
