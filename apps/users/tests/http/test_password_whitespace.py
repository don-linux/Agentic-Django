"""allauth's headless inputs are Django forms.CharField with strip=True, so the
spaces around a password never reach the validators or the hasher. ASVS 5.0
V6.2.8 asks for the password exactly as received; docs/security.md#passwords
records this as an upstream deviation. This test fails the day allauth stops
trimming, as a reminder to update that entry."""

from __future__ import annotations

from http import HTTPStatus

import pytest

from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db


def test_spaces_around_a_password_are_trimmed_before_it_is_checked() -> None:
    user = verified_user("trimmed@example.com")

    assert post_login(user.email, PASSWORD).status_code == HTTPStatus.OK
    assert post_login(user.email, f"  {PASSWORD}  ").status_code == HTTPStatus.OK
