"""A duplicate that passes the service's check and loses at the constraint is a 409.

Two requests can both pass the check a service runs before full_clean(); the
database constraint then refuses the second write. conflict_on_duplicate turns
that IntegrityError into the same already_exists conflict, and only for the
constraint the service names (docs/api.md#duplicates, ADR 0023).
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.db import IntegrityError
from django.db import connection

from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.db import conflict_on_duplicate
from core.exceptions import ConflictError

pytestmark = pytest.mark.django_db

EMAIL_CONSTRAINT = "users_user_email_ci_uniq"
MESSAGE = "A user with this email already exists."


def _create_case_variant(user: User) -> None:
    # The service's check would have found the row; a write that skips it is
    # what the database sees when a concurrent request commits first. update()
    # skips User.save(), which lowercases the email, so the case-insensitive
    # constraint is the one that refuses it.
    other = UserFactory.create(email="bob@example.com")
    local, domain = user.email.split("@")
    User.objects.filter(pk=other.pk).update(email=f"{local.upper()}@{domain}")


def _create_first_then_case_variant(user: User) -> None:
    User.objects.create(email="first@example.com", name="First")
    _create_case_variant(user)


def test_a_write_refused_by_the_named_constraint_is_409_already_exists() -> None:
    user = UserFactory.create(email="ana@example.com")

    with (
        pytest.raises(ConflictError) as excinfo,
        conflict_on_duplicate(
            constraint=EMAIL_CONSTRAINT, field="email", message=MESSAGE
        ),
    ):
        _create_case_variant(user)

    error = excinfo.value
    assert error.status_code == HTTPStatus.CONFLICT
    assert (error.code, error.message, error.extra) == (
        "already_exists",
        MESSAGE,
        {"field": "email"},
    )
    assert isinstance(error.__cause__, IntegrityError)


def test_the_transaction_stays_usable_and_the_block_rolls_back() -> None:
    user = UserFactory.create(email="ana@example.com")

    with (
        pytest.raises(ConflictError),
        conflict_on_duplicate(
            constraint=EMAIL_CONSTRAINT, field="email", message=MESSAGE
        ),
    ):
        _create_first_then_case_variant(user)

    # A query after the conflict runs: the block had its own savepoint.
    assert list(User.objects.values_list("email", flat=True)) == ["ana@example.com"]


def test_a_unique_violation_of_another_constraint_stays_an_integrity_error() -> None:
    user = UserFactory.create(email="ana@example.com")

    with (
        pytest.raises(IntegrityError),
        conflict_on_duplicate(
            constraint="users_user_pkey", field="email", message=MESSAGE
        ),
    ):
        _create_case_variant(user)


def test_a_check_violation_of_the_named_constraint_stays_an_integrity_error() -> None:
    # A CHECK constraint has a name too; only a unique violation is a duplicate.
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE TEMPORARY TABLE db_test_thing "
            "(size integer CONSTRAINT db_test_thing_size_positive CHECK (size > 0))"
        )

    with (
        pytest.raises(IntegrityError),
        conflict_on_duplicate(
            constraint="db_test_thing_size_positive", field="size", message=MESSAGE
        ),
        connection.cursor() as cursor,
    ):
        cursor.execute("INSERT INTO db_test_thing (size) VALUES (0)")


def test_a_block_that_writes_nothing_wrong_returns_normally() -> None:
    with conflict_on_duplicate(
        constraint=EMAIL_CONSTRAINT, field="email", message=MESSAGE
    ):
        User.objects.create(email="ana@example.com", name="Ana")

    assert User.objects.filter(email="ana@example.com").exists()
