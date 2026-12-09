"""user_public_id_by_email finds an account the way a login names it."""

from __future__ import annotations

import pytest

from apps.users.selectors import user_public_id_by_email
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_an_address_typed_differently_names_the_same_account() -> None:
    user = UserFactory.create(email="someone@example.com")

    assert user_public_id_by_email(email=" SomeOne@Example.com ") == user.public_id


def test_an_unknown_address_names_no_account() -> None:
    UserFactory.create(email="someone@example.com")

    assert user_public_id_by_email(email="nobody@example.com") is None
