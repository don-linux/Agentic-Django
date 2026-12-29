from __future__ import annotations

from typing import TYPE_CHECKING

from django.core.exceptions import PermissionDenied

from apps.users.models import User

if TYPE_CHECKING:
    import uuid

    from django.contrib.auth.base_user import AbstractBaseUser
    from django.db.models import QuerySet


def user_list(*, user: User) -> QuerySet[User]:
    """
    Users the requester may list, read and change: only themselves.

    PATCH /users/{user_id}/ looks its user up here too: before showing more users to
    somebody, give the changes a query of their own.
    """
    return User.objects.filter(pk=user.pk).order_by("public_id")


def user_lock(*, user: AbstractBaseUser) -> None:
    """
    Hold the user's row until the transaction ends.

    Refuses a deactivated account, even one that another request deactivated or erased
    since this one read it: a write would put personal data back.
    """
    # no_key: a row that points to the user can still be added meanwhile. The default
    # lock makes that insert wait, and two requests can then wait for each other.
    rows = User.objects.select_for_update(no_key=True)
    if not rows.filter(pk=user.pk, is_active=True):
        raise PermissionDenied


def user_public_id_by_email(*, email: str) -> uuid.UUID | None:
    """
    The public id of the user with this email address, or None.

    The address is normalized as User.save() stores it. For the security log
    (apps/users/signals.py), which names an account by its public id only.
    """
    return (
        User.objects.filter(email=User.objects.normalize_email(email))
        .values_list("public_id", flat=True)
        .first()
    )
