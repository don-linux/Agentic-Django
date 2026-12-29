from __future__ import annotations

from typing import TYPE_CHECKING
from typing import TypedDict
from typing import Unpack

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.adapter import get_adapter as get_usersessions_adapter
from allauth.usersessions.models import UserSession
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.users.models import User
from apps.users.signals import log_security_event
from core.exceptions import ApplicationError

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.db.models import QuerySet


class UserChanges(TypedDict, total=False):
    name: str


def user_lock(*, user: AbstractBaseUser) -> None:
    """
    Hold the user's row until the transaction ends.

    Refuses a deactivated account, even one that another request deactivated or erased
    since this one read it: a write would put personal data back.
    """
    rows = User.objects.select_for_update().filter(pk=user.pk, is_active=True)
    if not rows:
        raise PermissionDenied


@transaction.atomic
def user_update(*, user: User, **changes: Unpack[UserChanges]) -> User:
    """Change only the fields passed, so None can clear a nullable one."""
    user_lock(user=user)
    for field, value in changes.items():
        setattr(user, field, value)
    user.full_clean()
    user.save(update_fields=list(changes))
    return user


# An imported account may lack a password or hold an address Django refuses, and must
# still be possible to deactivate and erase.
_UNCHANGED = {"email", "password"}


@transaction.atomic
def user_deactivate(*, user: User) -> User:
    """
    Deactivate a user instead of deleting it, and sign it out everywhere.

    Deleting a User cascades to admin.LogEntry and allauth rows, losing the
    history of what that account did. An inactive user cannot log in.
    """
    user.is_active = False
    user.full_clean(exclude=_UNCHANGED)
    user.save(update_fields=["is_active"])
    sessions_end(sessions=UserSession.objects.filter(user=user))
    return user


@transaction.atomic
def user_sign_out(*, user: User) -> None:
    """End every session the user holds, leaving the account active."""
    sessions_end(sessions=UserSession.objects.filter(user=user))


@transaction.atomic
def user_reactivate(*, user: User) -> User:
    user.is_active = True
    user.full_clean(exclude=_UNCHANGED)
    user.save(update_fields=["is_active"])
    # A login that raced with the deactivation may have left a session behind;
    # reactivating must not bring it back.
    sessions_end(sessions=UserSession.objects.filter(user=user))
    return user


@transaction.atomic
def user_primary_email_sync(*, user: User) -> None:
    """
    Make `user.email` the user's primary allauth address.

    For writes that set User.email outside allauth (the admin). Another primary
    address is deleted; an existing address with this email is promoted as it
    is, and a new one is created verified, since staff typed it. Returns nothing:
    allauth ships no types, so its models would bring Any into this layer.
    """
    EmailAddress.objects.filter(user=user, primary=True).exclude(
        email=user.email,
    ).delete()
    email_address, _ = EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"primary": True, "verified": True},
    )
    if not email_address.primary:
        email_address.primary = True
        email_address.save(update_fields=["primary"])


def user_delete_account(*, user: User, password: str) -> None:
    """
    Erase the account at its owner's request, once they repeat the password.

    allauth checks it as at a login: it counts and logs the wrong ones. Staff ask
    another administrator, so a project never loses its last one this way.
    """
    if user.is_staff:
        msg = "A staff account is deleted by another administrator."
        raise ApplicationError(msg, code="staff_account")
    if not get_account_adapter().reauthenticate(user, password):
        msg = "The password is incorrect."
        raise ValidationError(
            {"password": ValidationError(msg, code="incorrect_password")}
        )
    user_anonymize(user=user)
    log_security_event("account_deleted", user_id=user.public_id)


ANONYMIZED_EMAIL_DOMAIN = "anonymized.invalid"


@transaction.atomic
def user_anonymize(*, user: User) -> User:
    """
    Erase the user's personal data and keep the row. Irreversible.

    The answer to an erasure request (docs/user-deletion.md#anonymize): rows that
    point at the user stay valid, but nothing left identifies the person. It
    deactivates the user first, which signs them out everywhere.
    """
    user_deactivate(user=user)
    anonymous = anonymized_email(user=user)
    user_scrub_admin_history(user=user, label=anonymous)
    EmailAddress.objects.filter(user=user).delete()
    Authenticator.objects.filter(user=user).delete()
    user.email = anonymous
    user.name = ""
    user.last_login = None
    user.set_unusable_password()
    user.full_clean()
    user.save(update_fields=["email", "name", "last_login", "password"])
    return user


def anonymized_email(*, user: User) -> str:
    return f"deleted-{user.public_id}@{ANONYMIZED_EMAIL_DOMAIN}"


def user_scrub_admin_history(*, user: User, label: str) -> None:
    """
    Replace the user's email in the admin history about the user.

    LogEntry.object_repr keeps str(user), the email, and only the entries the user
    wrote cascade with it. An entry about another of their rows, a deleted
    authenticator, names only its type. See docs/user-deletion.md#anonymize.
    """
    LogEntry.objects.filter(
        content_type=ContentType.objects.get_for_model(user), object_id=str(user.pk)
    ).update(object_repr=label)


@transaction.atomic
def sessions_end(*, sessions: QuerySet[UserSession]) -> None:
    """
    End these sessions and delete their UserSession rows.

    Through allauth's adapter: deleting the rows alone would leave each session
    working, and no sign-out would find it again. See docs/security.md#session-list.
    """
    get_usersessions_adapter().end_sessions(sessions)
