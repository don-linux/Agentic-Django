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

    # The loser gets what a second signup for a taken address gets right after
    # the first: allauth sends at most one email per address every 10 seconds
    # and answers 429 (test_a_second_signup_for_a_taken_address_answers_alike).
    assert sorted(statuses) == [HTTPStatus.UNAUTHORIZED, HTTPStatus.TOO_MANY_REQUESTS]
    assert User.objects.count() == 1
    assert EmailAddress.objects.count() == 1
    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_a_second_signup_for_a_taken_address_answers_alike() -> None:
    statuses = [
        Client()
        .post(
            SIGNUP_URL,
            {"email": email, "password": PASSWORD},
            content_type="application/json",
        )
        .status_code
        for email in ROUNDS[1]
    ]

    assert statuses == [HTTPStatus.UNAUTHORIZED, HTTPStatus.TOO_MANY_REQUESTS]


def _refuse_every_address(**_kwargs: object) -> None:
    msg = "another constraint"
    raise IntegrityError(msg)


@pytest.mark.django_db(transaction=True)
def test_an_integrity_error_of_another_constraint_fails_the_signup_whole() -> None:
    # Only a lost race for the address is validated again; any other error is a
    # 500 that leaves no account behind.
    pre_save.connect(_refuse_every_address, sender=EmailAddress)
    try:
        response = Client(raise_request_exception=False).post(
            SIGNUP_URL,
            {"email": "other@example.com", "password": PASSWORD},
            content_type="application/json",
        )
    finally:
        pre_save.disconnect(_refuse_every_address, sender=EmailAddress)

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert not User.objects.exists()
