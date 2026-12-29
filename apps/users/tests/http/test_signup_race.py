"""Concurrent signups for one address, against PostgreSQL (docs/api.md)."""

from __future__ import annotations

import threading
from http import HTTPStatus

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.db import IntegrityError
from django.db import connection
from django.db.models.signals import pre_save
from django.test import Client

from apps.users.models import User
from core.tests.credentials import PASSWORD

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
# Each round is two requests for one address, written as a client may send it.
ROUNDS = (
    ("race@example.com", "race@example.com"),
    ("case@example.com", "CASE@Example.com"),
    ("space@example.com", " space@example.com "),
)


def _signup_at_once(emails: tuple[str, ...]) -> list[int]:
    start = threading.Barrier(len(emails))
    statuses: list[int] = [0] * len(emails)

    def sign_up(index: int) -> None:
        try:
            start.wait()
            response = Client(raise_request_exception=False).post(
                SIGNUP_URL,
                {"email": emails[index], "password": PASSWORD},
                content_type="application/json",
            )
            statuses[index] = response.status_code
        finally:
            # Each thread has its own connection; the test database is
            # dropped at the end only once every one is closed.
            connection.close()

    threads = [threading.Thread(target=sign_up, args=(i,)) for i in range(len(emails))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return statuses


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("emails", ROUNDS)
def test_racing_signups_for_one_address_create_one_account_and_no_error(
    emails: tuple[str, str],
) -> None:
    statuses = _signup_at_once(emails)

    # The winner is asked for its code. The other gets email_taken if it lost at the
    # insert, or allauth's 429 for a second email if it came just after.
    assert HTTPStatus.UNAUTHORIZED in statuses
    assert set(statuses) <= {
        HTTPStatus.UNAUTHORIZED,
        HTTPStatus.BAD_REQUEST,
        HTTPStatus.TOO_MANY_REQUESTS,
    }
    assert User.objects.count() == 1
    assert EmailAddress.objects.count() == 1
    assert len(mail.outbox) == 1


@pytest.mark.django_db(transaction=True)
def test_a_signup_that_loses_the_race_is_told_the_address_is_taken() -> None:
    def another_signup_wins(instance: User, **_: object) -> None:
        # Between allauth's check and the insert, on another connection's behalf.
        pre_save.disconnect(another_signup_wins, sender=User)
        User.objects.create_user(email=instance.email, password=PASSWORD)

    pre_save.connect(another_signup_wins, sender=User)

    response = Client().post(
        SIGNUP_URL,
        {"email": "late@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert [(e["param"], e["code"]) for e in response.json()["errors"]] == [
        ("email", "email_taken")
    ]
    assert User.objects.count() == 1


def _refuse_every_user(**_: object) -> None:
    msg = "another constraint"
    raise IntegrityError(msg)


@pytest.mark.django_db
def test_an_integrity_error_of_another_constraint_stays_an_error() -> None:
    pre_save.connect(_refuse_every_user, sender=User)
    try:
        response = Client(raise_request_exception=False).post(
            SIGNUP_URL,
            {"email": "other@example.com", "password": PASSWORD},
            content_type="application/json",
        )
    finally:
        pre_save.disconnect(_refuse_every_user, sender=User)

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
