"""django-axes locks the admin login only; allauth headless logins are untouched."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from apps.users.models import User
    from core.tests.clock import Clock

pytestmark = pytest.mark.django_db

WRONG_PASSWORD = "Wrong-H0rse-Battery"
HEADLESS_LOGIN = "/_allauth/app/v1/auth/login"
# The documented defaults (docs/security.md#admin-lockout): five failures, then
# 15 minutes locked.
FAILURE_LIMIT = 5
COOLOFF_SECONDS = 15 * 60
OTHER_IP = "198.51.100.9"


def _staff(email: str) -> User:
    user = UserFactory.create(
        email=email, password=PASSWORD, is_staff=True, is_superuser=True
    )
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=True
    )
    return user


@pytest.fixture
def staff() -> User:
    return _staff("staff@example.com")


def _admin_login(
    client: Client, password: str, username: str = "staff@example.com"
) -> int:
    response = client.post(
        reverse("admin:login"), {"username": username, "password": password}
    )
    return response.status_code


def _logged_in(client: Client) -> bool:
    return "_auth_user_id" in client.session


def _fail_admin_logins(client: Client, times: int = FAILURE_LIMIT) -> None:
    for _ in range(times):
        _admin_login(client, WRONG_PASSWORD)


@pytest.mark.usefixtures("staff")
def test_admin_login_locks_after_failure_limit() -> None:
    client = Client()
    _fail_admin_logins(client)

    status = _admin_login(client, PASSWORD)

    assert status == HTTPStatus.TOO_MANY_REQUESTS
    assert not _logged_in(client)


@pytest.mark.usefixtures("staff")
@pytest.mark.parametrize("username", ["STAFF@example.com", " Staff@Example.com "])
def test_the_lockout_holds_for_the_same_address_spelled_differently(
    username: str,
) -> None:
    client = Client()
    _fail_admin_logins(client)

    status = _admin_login(client, PASSWORD, username=username)

    assert status == HTTPStatus.TOO_MANY_REQUESTS
    assert not _logged_in(client)


@pytest.mark.usefixtures("staff")
def test_failures_below_the_limit_never_lock_and_a_login_clears_them() -> None:
    for _ in range(2):
        client = Client()
        _fail_admin_logins(client, FAILURE_LIMIT - 1)

        status = _admin_login(client, PASSWORD)

        assert status == HTTPStatus.FOUND
        assert _logged_in(client)


@pytest.mark.usefixtures("staff")
def test_the_lockout_holds_for_the_whole_cooloff(clock: Clock) -> None:
    _fail_admin_logins(Client())
    clock.advance(COOLOFF_SECONDS - 1)

    status = _admin_login(Client(), PASSWORD)

    assert status == HTTPStatus.TOO_MANY_REQUESTS


@pytest.mark.usefixtures("staff")
def test_the_lockout_ends_after_the_cooloff(clock: Clock) -> None:
    # A login during the lockout starts the cooloff again (axes's default), so
    # the only attempt comes after it.
    _fail_admin_logins(Client())
    clock.advance(COOLOFF_SECONDS + 1)
    client = Client()

    status = _admin_login(client, PASSWORD)

    assert status == HTTPStatus.FOUND
    assert _logged_in(client)


@pytest.mark.usefixtures("staff")
def test_a_lockout_holds_one_username_from_one_ip_only() -> None:
    _staff("other-staff@example.com")
    _fail_admin_logins(Client())

    same_ip_other_user = _admin_login(
        Client(), PASSWORD, username="other-staff@example.com"
    )
    other_ip_same_user = _admin_login(Client(REMOTE_ADDR=OTHER_IP), PASSWORD)

    assert same_ip_other_user == HTTPStatus.FOUND
    assert other_ip_same_user == HTTPStatus.FOUND


def test_admin_lockout_does_not_block_headless_login(
    staff: User, client: Client
) -> None:
    _fail_admin_logins(Client())

    response = client.post(
        HEADLESS_LOGIN,
        {"email": staff.email, "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.OK


def test_failed_headless_logins_do_not_count_toward_admin_lockout(
    staff: User, client: Client
) -> None:
    for _ in range(FAILURE_LIMIT):
        response = client.post(
            HEADLESS_LOGIN,
            {"email": staff.email, "password": WRONG_PASSWORD},
            content_type="application/json",
        )
        # allauth's own JSON error, never an axes lockout (plain-text 429).
        assert response.status_code == HTTPStatus.BAD_REQUEST
    client = Client()

    status = _admin_login(client, PASSWORD)

    assert status == HTTPStatus.FOUND
    assert _logged_in(client)
