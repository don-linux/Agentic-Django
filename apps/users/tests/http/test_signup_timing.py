"""A signup costs one password hash whether or not the address has an account.

Without it, a signup with a taken address answers several times faster than one
with a new address, and the delay tells which addresses have an account. See
docs/auth/threat-model.md#signup.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import ClassVar
from typing import override

import pytest
from django.contrib.auth.hashers import MD5PasswordHasher
from django.test import Client

from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"


class CountingHasher(MD5PasswordHasher):
    """The test settings' hasher, counting the passwords it hashes."""

    hashed: ClassVar[int] = 0

    @override
    def encode(self, password: str, salt: str) -> str:
        CountingHasher.hashed += 1
        return super().encode(password, salt)


def _hashes_for_signup(email: str) -> int:
    CountingHasher.hashed = 0
    response = Client().post(
        SIGNUP_URL,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED, response.content
    return CountingHasher.hashed


def test_a_signup_with_a_taken_address_hashes_a_password_like_a_new_signup(
    settings: Settings,
) -> None:
    settings.PASSWORD_HASHERS = [f"{__name__}.CountingHasher"]
    UserFactory.create(email="taken@example.com")

    new_signup = _hashes_for_signup("new@example.com")
    taken_signup = _hashes_for_signup("taken@example.com")

    assert new_signup == 1
    assert taken_signup == new_signup
