"""Users are never deleted through the ORM (docs/user-deletion/)."""

from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress
from django.db.models import ProtectedError

from apps.users.models import User
from apps.users.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_user_delete_is_refused() -> None:
    user = UserFactory.create()

    with pytest.raises(ProtectedError, match="hard_delete_user"):
        user.delete()

    assert User.objects.filter(pk=user.pk).exists()


@pytest.mark.parametrize("scope", ["filter", "all"])
def test_queryset_delete_is_refused(scope: str) -> None:
    user = UserFactory.create()
    queryset = (
        User.objects.filter(pk=user.pk) if scope == "filter" else User.objects.all()
    )

    with pytest.raises(ProtectedError):
        queryset.delete()

    assert User.objects.filter(pk=user.pk).exists()


def test_hard_delete_removes_the_users_and_counts_the_cascade() -> None:
    user = UserFactory.create()
    EmailAddress.objects.create(user=user, email=user.email, primary=True)
    kept = UserFactory.create()

    total, deleted = User.objects.get_queryset().filter(pk=user.pk).hard_delete()

    assert deleted == {"users.User": 1, "account.EmailAddress": 1}
    assert total == sum(deleted.values())
    assert list(User.objects.values_list("pk", flat=True)) == [kept.pk]
