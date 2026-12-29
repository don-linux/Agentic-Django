from __future__ import annotations

import pytest

from apps.users.adapters import HeadlessAdapter
from apps.users.models import User


@pytest.mark.django_db
def test_a_user_has_no_id_until_it_is_saved() -> None:
    unsaved = User(email="unsaved@example.com", name="Draft")

    assert "id" not in HeadlessAdapter().serialize_user(unsaved)
