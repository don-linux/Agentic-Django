from __future__ import annotations

from unittest import mock

import pytest
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.models import UserSession
from django.contrib.admin.models import CHANGE
from django.contrib.admin.models import LogEntry
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.users.models import User
from apps.users.services import user_anonymize
from apps.users.tests.factories import UserFactory
from core.tests.accounts import stored_session
from core.tests.accounts import verified_user

pytestmark = pytest.mark.django_db

EMAIL = "erase-me@example.com"


def _verified_user() -> User:
    return verified_user(EMAIL, name="Ada Lovelace")


def test_anonymize_erases_personal_data_and_keeps_the_row() -> None:
    user = _verified_user()
    public_id = user.public_id
    # A user who has signed in, so that clearing last_login is observable.
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    # A service returns the instance it wrote (docs/ARCHITECTURE.md).
    assert user_anonymize(user=user) is user

    user = User.objects.get(pk=user.pk)
    assert user.public_id == public_id
    assert user.email == f"deleted-{public_id}@anonymized.invalid"
    assert user.name == ""
    assert user.last_login is None
    assert user.has_usable_password() is False
    assert user.is_active is False


def test_anonymize_removes_addresses_and_authenticators() -> None:
    user = _verified_user()
    Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={})

    user_anonymize(user=user)

    assert not EmailAddress.objects.filter(user=user).exists()
    assert not Authenticator.objects.filter(user=user).exists()


def test_anonymize_signs_the_user_out_and_frees_the_email() -> None:
    user = _verified_user()
    session_key = stored_session(user)

    user_anonymize(user=user)

    assert not Session.objects.filter(session_key=session_key).exists()
    # The row holds the IP address and the user agent.
    assert not UserSession.objects.filter(user=user).exists()
    assert not User.objects.filter(email=EMAIL).exists()
    UserFactory.create(email=EMAIL)


def test_anonymize_scrubs_the_admin_history() -> None:
    user = _verified_user()
    staff = UserFactory.create(is_staff=True)
    bystander = UserFactory.create()
    # Another user, and another model's row with the same key: both stay.
    rows = [
        (User, user.pk, str(user)),
        (User, bystander.pk, str(bystander)),
        (Group, user.pk, "editors"),
    ]
    for model, pk, label in rows:
        LogEntry.objects.create(
            user=staff,
            content_type=ContentType.objects.get_for_model(model),
            object_id=str(pk),
            object_repr=label,
            action_flag=CHANGE,
        )

    user_anonymize(user=user)

    assert sorted(LogEntry.objects.values_list("object_repr", flat=True)) == sorted(
        [f"deleted-{user.public_id}@anonymized.invalid", str(bystander), "editors"]
    )


def test_anonymize_rolls_back_when_full_clean_fails() -> None:
    user = _verified_user()

    # The first full_clean is user_deactivate's; the second, anonymize's own.
    with (
        mock.patch.object(
            User, "full_clean", side_effect=[None, ValidationError("bad")]
        ),
        pytest.raises(ValidationError),
    ):
        user_anonymize(user=user)

    user.refresh_from_db()
    assert user.email == EMAIL
    assert user.is_active is True
    assert EmailAddress.objects.filter(user=user).exists()
