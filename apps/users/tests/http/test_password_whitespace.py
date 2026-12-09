"""allauth's headless inputs are Django forms.CharField with strip=True, so the
spaces around a password never reach the validators or the hasher. ASVS 5.0
V6.2.8 asks for the password exactly as received; docs/asvs.md records this as an
upstream deviation. This test fails the day allauth stops trimming, as a reminder
to update that entry."""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.test import Client

from core.tests.accounts import LOGIN_URL
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db


def _login(email: str, password: str) -> HTTPStatus:
    response = Client().post(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )
    return HTTPStatus(response.status_code)


def test_spaces_around_a_password_are_trimmed_before_it_is_checked() -> None:
    user = verified_user("trimmed@example.com")

    assert _login(user.email, PASSWORD) == HTTPStatus.OK
    assert _login(user.email, f"  {PASSWORD}  ") == HTTPStatus.OK
