"""What every service that writes a user has to respect, whatever it does."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest import mock

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from apps.users.models import User
from apps.users.services import user_anonymize
from apps.users.services import user_deactivate
from apps.users.services import user_primary_email_sync
from apps.users.services import user_reactivate
from apps.users.services import user_sign_out
from apps.users.services import user_update
from apps.users.tests.factories import UserFactory
from core.tests.accounts import stored_session
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.django_db

SESSIONS_END = "apps.users.services.sessions_end"
ADDRESS_SAVE = "allauth.account.models.EmailAddress.save"


def _stored(user: User) -> list[object]:
    """Everything the database holds about the user."""
    keys = UserSession.objects.filter(user=user).values("session_key")
    return [
        list(User.objects.filter(pk=user.pk).values()),
        list(EmailAddress.objects.filter(user=user).order_by("pk").values()),
        list(Authenticator.objects.filter(user=user).values()),
        list(UserSession.objects.filter(user=user).values()),
        list(Session.objects.filter(session_key__in=keys).values()),
    ]


def _full_account(email: str) -> User:
    """A user with a row in every table that an account uses."""
    user = verified_user(email, name="Ada Lovelace")
    User.objects.filter(pk=user.pk).update(last_login=timezone.now())
    EmailAddress.objects.create(user=user, email=f"second-{email}", verified=True)
    Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={})
    stored_session(user)
    return user


@pytest.mark.parametrize(
    "service",
    [
        user_anonymize,
        user_deactivate,
        user_primary_email_sync,
        user_reactivate,
        user_sign_out,
        lambda user: user_update(user=user, name="New name"),
    ],
)
def test_a_write_leaves_every_other_user_alone(
    service: Callable[..., object],
) -> None:
    user, other = _full_account("one@example.com"), _full_account("two@example.com")
    before = _stored(other)

    service(user=user)

    assert _stored(other) == before


@pytest.mark.parametrize("service", [user_anonymize, user_deactivate, user_reactivate])
def test_a_stale_user_does_not_undo_another_write(
    service: Callable[..., object],
) -> None:
    user = UserFactory.create(is_superuser=True)
    User.objects.filter(pk=user.pk).update(is_superuser=False)

    service(user=user)

    assert User.objects.get(pk=user.pk).is_superuser is False


@pytest.mark.parametrize(
    ("service", "failing"),
    [
        (user_deactivate, SESSIONS_END),
        (user_reactivate, SESSIONS_END),
        (user_primary_email_sync, ADDRESS_SAVE),
    ],
)
def test_a_write_that_fails_halfway_changes_nothing(
    service: Callable[..., object], failing: str
) -> None:
    user = _full_account("one@example.com")
    User.objects.filter(pk=user.pk).update(is_active=service is not user_reactivate)
    # What the admin sets before it calls user_primary_email_sync.
    user.email = "new@example.com"
    before = _stored(user)

    with mock.patch(failing, side_effect=RuntimeError), pytest.raises(RuntimeError):
        service(user=user)

    assert _stored(user) == before


def test_an_account_deactivated_since_it_was_read_is_not_written() -> None:
    user = UserFactory.create()
    # An active account beside it, which must not count as this one.
    UserFactory.create()
    User.objects.filter(pk=user.pk).update(is_active=False)

    with pytest.raises(PermissionDenied):
        user_update(user=user, name="New name")
