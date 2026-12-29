from __future__ import annotations

from typing import TYPE_CHECKING

from apps.users.models import User

if TYPE_CHECKING:
    import uuid

    from django.db.models import QuerySet


def user_list(*, user: User) -> QuerySet[User]:
    """
    Users the requester may list, read and change: only themselves.

    PATCH /users/{user_id}/ looks its user up here too: before showing more users to
    somebody, give the changes a query of their own.
    """
    return User.objects.filter(pk=user.pk).order_by("public_id")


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
