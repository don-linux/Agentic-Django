from __future__ import annotations

import unicodedata
from typing import TYPE_CHECKING
from typing import override

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.hashers import make_password
from django.db.models import ProtectedError
from django.db.models import QuerySet

if TYPE_CHECKING:
    from .models import User

# Deleting a user cascades into admin.LogEntry, allauth and MFA rows. Users are
# deactivated or anonymized instead; only `manage.py hard_delete_user` removes
# the row (docs/user-deletion.md).
USER_DELETE_BLOCKED = (
    "Users are not deleted through the ORM: deactivate or anonymize them "
    "(apps.users.services), or run `manage.py hard_delete_user`."
)


class UserQuerySet(QuerySet["User"]):
    @override
    def delete(self) -> tuple[int, dict[str, int]]:
        raise ProtectedError(USER_DELETE_BLOCKED, set(self))

    def hard_delete(self) -> tuple[int, dict[str, int]]:
        """
        Delete these users and every row that cascades from them.

        Django's QuerySet.delete(), which delete() refuses: the total and the rows
        deleted per model label. Only `manage.py hard_delete_user` calls it
        (docs/user-deletion.md#hard-delete).
        """
        return super().delete()


class UserManager(BaseUserManager["User"]):
    """
    The email-login manager that Django's guide writes for a model without username.

    Django's own UserManager expects a `username` field, so its creators cannot
    build this User (docs/DECISIONS.md#accounts-and-data).
    """

    use_in_migrations = True

    @override
    def get_queryset(self) -> UserQuerySet:
        return UserQuerySet(self.model, using=self._db)

    @override
    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """
        NFKC-normalize, strip and lowercase the whole address.

        Django's default lowercases only the domain.
        """
        if not email:
            return ""
        return unicodedata.normalize("NFKC", email).strip().lower()

    @override
    def get_by_natural_key(self, username: str | None) -> User:
        # Django's login backend and commands look an address up with it. Not
        # normalize_email(): allauth counts failed logins per lowercased address, so
        # each Unicode spelling that opened the account would have its own count.
        return super().get_by_natural_key((username or "").strip().lower())

    def create_user(
        self, email: str, password: str | None = None, **extra_fields: object
    ) -> User:
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self, email: str, password: str | None = None, **extra_fields: object
    ) -> User:
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            msg = "Superuser must have is_staff=True."
            raise ValueError(msg)
        if extra_fields.get("is_superuser") is not True:
            msg = "Superuser must have is_superuser=True."
            raise ValueError(msg)
        return self._create_user(email, password, **extra_fields)

    def _create_user(
        self, email: str, password: str | None, **extra_fields: object
    ) -> User:
        # User.save() does this too, but a migration's historical User has no save().
        email = self.normalize_email(email)
        if not email:
            msg = "The given email must be set"
            raise ValueError(msg)
        user = self.model(email=email, **extra_fields)
        user.password = make_password(password)
        user.save(using=self._db)
        return user
