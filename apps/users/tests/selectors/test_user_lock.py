"""What user_lock holds back, and what it lets through, against PostgreSQL."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.db import OperationalError
from django.db import connection
from django.db import transaction

from apps.users.selectors import user_lock
from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from apps.users.models import User

pytestmark = pytest.mark.django_db(transaction=True)


def _do_not_wait() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SET LOCAL lock_timeout = '500ms'")


def _add_a_row_of(user: User) -> None:
    try:
        with transaction.atomic():
            _do_not_wait()
            EmailAddress.objects.create(user=user, email="second@example.com")
    finally:
        connection.close()


def _lock(user: User) -> None:
    try:
        with transaction.atomic():
            _do_not_wait()
            user_lock(user=user)
    finally:
        connection.close()


def test_another_request_can_add_a_row_of_a_locked_user() -> None:
    # Two requests that each hold a row the other needs would end in a deadlock.
    user = UserFactory.create()

    with ThreadPoolExecutor(max_workers=1) as other, transaction.atomic():
        user_lock(user=user)
        other.submit(_add_a_row_of, user).result()

    assert EmailAddress.objects.filter(user=user, email="second@example.com").exists()


def test_two_requests_never_hold_the_lock_at_once() -> None:
    user = UserFactory.create()

    with ThreadPoolExecutor(max_workers=1) as other, transaction.atomic():
        user_lock(user=user)
        with pytest.raises(OperationalError, match="lock timeout"):
            other.submit(_lock, user).result()
