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
from django.contrib.sessions.backends.cached_db import SessionStore
from django.contrib.sessions.models import Session
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.users.models import User
from apps.users.services import user_anonymize
from apps.users.tests.factories import UserFactory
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
    bystander = UserFactory.create(last_login=user.last_login)

    # A service returns the instance it wrote (docs/ARCHITECTURE.md).
    assert user_anonymize(user=user) is user

    user = User.objects.get(pk=user.pk)
    assert user.public_id == public_id
    assert user.email == f"deleted-{public_id}@anonymized.invalid"
    assert user.name == ""
    assert user.last_login is None
    assert user.has_usable_password() is False
    assert user.is_active is False
    bystander.refresh_from_db()
    assert bystander.last_login is not None


def test_anonymize_removes_addresses_and_authenticators() -> None:
    user = _verified_user()
    Authenticator.objects.create(user=user, type=Authenticator.Type.TOTP, data={})

    user_anonymize(user=user)

    assert not EmailAddress.objects.filter(user=user).exists()
    assert not Authenticator.objects.filter(user=user).exists()


def test_anonymize_signs_the_user_out_and_frees_the_email() -> None:
    user = _verified_user()
    # What a login leaves behind (docs/security.md#session-list).
    store = SessionStore()
    store["_auth_user_id"] = str(user.pk)
    store.create()
    session_key = store.session_key
    assert session_key is not None
    UserSession.objects.create(
        user=user, session_key=session_key, ip="127.0.0.1", user_agent="test"
    )

    user_anonymize(user=user)

    assert not Session.objects.filter(session_key=session_key).exists()
    assert not User.objects.filter(email=EMAIL).exists()
    UserFactory.create(email=EMAIL)


def test_anonymize_scrubs_the_admin_history() -> None:
    user = _verified_user()
    LogEntry.objects.create(
        user=UserFactory.create(is_staff=True),
        content_type=ContentType.objects.get_for_model(User),
        object_id=str(user.pk),
        object_repr=str(user),
        action_flag=CHANGE,
    )

    user_anonymize(user=user)

    assert list(LogEntry.objects.values_list("object_repr", flat=True)) == [
        f"deleted-{user.public_id}@anonymized.invalid",
    ]


def test_anonymize_scrubs_the_admin_history_of_the_email_addresses() -> None:
    user = _verified_user()
    address = EmailAddress.objects.get(user=user)
    LogEntry.objects.create(
        user=UserFactory.create(is_staff=True),
        content_type=ContentType.objects.get_for_model(EmailAddress),
        object_id=str(address.pk),
        object_repr=str(address),
        action_flag=CHANGE,
    )

    user_anonymize(user=user)

    assert list(LogEntry.objects.values_list("object_repr", flat=True)) == [
        f"deleted-{user.public_id}@anonymized.invalid",
    ]


def test_anonymize_scrubs_the_admin_history_of_the_authenticators() -> None:
    user = _verified_user()
    mine = Authenticator.objects.create(
        user=user, type=Authenticator.Type.TOTP, data={}
    )
    theirs = Authenticator.objects.create(
        user=UserFactory.create(), type=Authenticator.Type.TOTP, data={}
    )
    staff = UserFactory.create(is_staff=True)

    def log(model: type[Authenticator | Group], pk: int, label: str) -> int:
        entry = LogEntry.objects.create(
            user=staff,
            content_type=ContentType.objects.get_for_model(model),
            object_id=str(pk),
            object_repr=label,
            action_flag=CHANGE,
        )
        return entry.pk

    about_mine = log(Authenticator, mine.pk, str(mine))
    # Another user's authenticator, and another model's row with the same key.
    about_theirs = log(Authenticator, theirs.pk, str(theirs))
    about_a_group = log(Group, mine.pk, "Support")

    user_anonymize(user=user)

    assert dict(LogEntry.objects.values_list("pk", "object_repr")) == {
        about_mine: f"deleted-{user.public_id}@anonymized.invalid",
        about_theirs: str(theirs),
        about_a_group: "Support",
    }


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
