"""A query parameter sent twice is read the same way every time: the last value
wins, and the request is validated, never half-read (ASVS 5.0 V15.3.7)."""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.test import Client

from core.tests.accounts import session_token

pytestmark = pytest.mark.django_db

USERS_URL = "/api/v1/users/"


def test_a_repeated_parameter_takes_its_last_value() -> None:
    client = Client(headers={"X-Session-Token": session_token("hpp@example.com")})

    first = client.get(f"{USERS_URL}?page=1")
    second = client.get(f"{USERS_URL}?page=2")
    both = client.get(f"{USERS_URL}?page=1&page=2")

    assert both.json() == second.json()
    assert both.json() != first.json()


def test_a_repeated_parameter_is_validated_by_its_last_value() -> None:
    client = Client(headers={"X-Session-Token": session_token("hpp2@example.com")})

    valid_last = client.get(f"{USERS_URL}?page=abc&page=1")
    invalid_last = client.get(f"{USERS_URL}?page=1&page=abc")

    assert valid_last.status_code == HTTPStatus.OK
    assert invalid_last.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
