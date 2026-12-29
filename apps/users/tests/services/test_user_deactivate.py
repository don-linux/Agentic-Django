"""user_deactivate and user_reactivate, framework-neutral: sessions are made
and read with the session store, never through an HTTP client
(docs/ARCHITECTURE.md#services-and-selectors)."""

from __future__ import annotations

from unittest import mock

import pytest
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError

from apps.users.models import User
from apps.users.services import anonymized_email
from apps.users.services import user_anonymize
from apps.users.services import user_deactivate
from apps.users.services import user_reactivate
from core.tests.accounts import stored_session
from core.tests.accounts import verified_user

pytestmark = pytest.mark.django_db


def _signed_in(key: str) -> bool:
    return Session.objects.filter(session_key=key).exists()


def test_deactivate_sets_the_flag_and_signs_the_user_out() -> None:
    user = verified_user("leaving@example.com")
    key = stored_session(user)

    # A service returns the instance it wrote (docs/ARCHITECTURE.md).
    assert user_deactivate(user=user) is user

    user.refresh_from_db()
    assert user.is_active is False
    assert not _signed_in(key)


def test_deactivate_rolls_back_when_full_clean_fails() -> None:
    user = verified_user("leaving@example.com")
    key = stored_session(user)

    with (
        mock.patch.object(User, "full_clean", side_effect=ValidationError("bad")),
        pytest.raises(ValidationError),
    ):
        user_deactivate(user=user)

    user.refresh_from_db()
    assert user.is_active is True
    assert _signed_in(key)


def test_reactivate_rolls_back_when_full_clean_fails(user: User) -> None:
    user_deactivate(user=user)

    with (
        mock.patch.object(User, "full_clean", side_effect=ValidationError("bad")),
        pytest.raises(ValidationError),
    ):
        user_reactivate(user=user)

    user.refresh_from_db()
    assert user.is_active is False


def test_reactivate_drops_sessions_left_while_inactive(user: User) -> None:
    user_deactivate(user=user)
    # A login that raced with the deactivation and kept its session.
    key = stored_session(user)

    user_reactivate(user=user)

    assert not _signed_in(key)


@pytest.mark.parametrize("email", ["imported@example.com", "legacy@intranet"])
def test_an_imported_account_can_still_be_deactivated_and_erased(email: str) -> None:
    # No password, and an address without a TLD: full_clean() refuses both.
    user = User.objects.create(email=email)

    user_deactivate(user=user)
    user_reactivate(user=user)
    user_anonymize(user=user)

    user.refresh_from_db()
    assert user.is_active is False
    assert user.email == anonymized_email(user=user)
