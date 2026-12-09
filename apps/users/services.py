from __future__ import annotations

from typing import TYPE_CHECKING

from allauth.account.models import EmailAddress
from allauth.mfa.models import Authenticator
from allauth.usersessions.adapter import get_adapter as get_usersessions_adapter
from allauth.usersessions.models import UserSession
from django.contrib.admin.models import LogEntry
from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import Q

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


@transaction.atomic
def user_update(*, user: User, name: str) -> User:
    user.name = name
    user.full_clean()
    user.save(update_fields=["name"])
    return user


@transaction.atomic
def user_deactivate(*, user: User) -> User:
    """
    Deactivate a user instead of deleting it, and sign it out everywhere.

    Deleting a User cascades to admin.LogEntry and allauth rows, losing the
    history of what that account did. An inactive user cannot log in.
    """
    user.is_active = False
    user.full_clean()
    user.save(update_fields=["is_active"])
    _delete_sessions(user=user)
    return user


@transaction.atomic
def user_sign_out(*, user: User) -> None:
    """End every session the user holds, leaving the account active."""
    _delete_sessions(user=user)


@transaction.atomic
def user_reactivate(*, user: User) -> User:
    user.is_active = True
    user.full_clean()
    user.save(update_fields=["is_active"])
    # A login that raced with the deactivation may have left a session behind;
    # reactivating must not bring it back.
    _delete_sessions(user=user)
    return user


@transaction.atomic
def user_primary_email_sync(*, user: User, verify: bool = False) -> None:
    """
    Make `user.email` the user's primary allauth address.

    For writes that set User.email outside allauth (the admin, seed_dev). Another
    primary address is deleted; an existing address with this email is promoted
    as it is, and a new one is created verified, since staff typed it. With
    verify=True an existing address is verified too (seed_dev vouches for its
    users). Returns nothing: allauth ships no types, so its models would bring
    Any into this layer.
    """
    EmailAddress.objects.filter(user=user, primary=True).exclude(
        email=user.email,
    ).delete()
    email_address, _ = EmailAddress.objects.get_or_create(
        user=user,
        email=user.email,
        defaults={"primary": True, "verified": True},
    )
    update_fields: list[str] = []
    if not email_address.primary:
        email_address.primary = True
        update_fields.append("primary")
    if verify and not email_address.verified:
        email_address.verified = True
        update_fields.append("verified")
    if update_fields:
        email_address.save(update_fields=update_fields)


ANONYMIZED_EMAIL_DOMAIN = "anonymized.invalid"


@transaction.atomic
def user_anonymize(*, user: User) -> User:
    """
    Erase the user's personal data and keep the row. Irreversible.

    The answer to an erasure request (docs/user-deletion/anonymize.md): rows that
    point at the user stay valid, but nothing left identifies the person. It
    deactivates the user first, which signs them out everywhere.
    """
    user_deactivate(user=user)
    anonymous = anonymized_email(user=user)
    # Before the delete below: it needs the email address rows to find them.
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


@transaction.atomic
def email_release_unverified_claims(*, email: str) -> list[User]:
    """
    Anonymize the unused accounts that signed up with `email`, just verified.

    allauth lets several accounts hold an address unverified and only one verify
    it, so once it is verified the others can never verify it, and with
    mandatory verification an account that signed up with it cannot sign in.
    One that never did, has no verified address and is not staff was made with
    someone else's address: anonymizing it frees the address for its owner. An
    account that was used keeps its row, and `EmailView` keeps refusing to make
    the address primary elsewhere. Returns the anonymized users.
    See docs/auth/threat-model.md#squatted-addresses.
    """
    claims = EmailAddress.objects.filter(
        email__iexact=email, verified=False
    ).select_related("user")
    anonymized = []
    for claim in claims:
        user = claim.user
        used = (
            user.is_staff
            or user.is_superuser
            or user.last_login is not None
            or EmailAddress.objects.filter(user=user, verified=True).exists()
        )
        if not used:
            anonymized.append(user_anonymize(user=user))
    return anonymized


def anonymized_email(*, user: User) -> str:
    return f"deleted-{user.public_id}@{ANONYMIZED_EMAIL_DOMAIN}"


def user_scrub_admin_history(*, user: User, label: str) -> None:
    """
    Replace the user's email in the admin history about the user and its rows.

    LogEntry.object_repr keeps str(obj), which is the email for the user and its
    allauth email addresses, and only rows the user wrote cascade with it.
    See docs/user-deletion/anonymize.md.
    """
    rows = {
        type(user): [user.pk],
        EmailAddress: list(
            EmailAddress.objects.filter(user=user).values_list("pk", flat=True)
        ),
        Authenticator: list(
            Authenticator.objects.filter(user=user).values_list("pk", flat=True)
        ),
    }
    # One query for the three content types when the cache is cold.
    content_types = ContentType.objects.get_for_models(*rows)
    about_user = Q()
    for model, pks in rows.items():
        about_user |= Q(
            content_type=content_types[model],
            object_id__in=[str(pk) for pk in pks],
        )
    LogEntry.objects.filter(about_user).update(object_repr=label)


def _delete_sessions(*, user: User) -> None:
    """
    End the user's sessions (X-Session-Token too), in the DB and cache.

    allauth's UserSession rows name each session of the user, so no other
    user's session is read. allauth's adapter ends each one through the session
    engine: a queryset delete would leave the cached_db copy, and the token
    would keep working. Inside the caller's transaction, so a Valkey outage
    rolls the sign-out back. See docs/security.md#session-list.
    """
    sessions_end(sessions=UserSession.objects.filter(user=user))


def sessions_end(*, sessions: QuerySet[UserSession]) -> None:
    """
    End these sessions, in the DB and cache, and delete their UserSession rows.

    Through allauth's adapter and the session engine, so the cached copy goes
    too. Deleting the rows alone would leave each session working, and no
    sign-out would find it again. In one transaction: a Valkey outage rolls
    the rows back with the sessions. See docs/security.md#session-list.
    """
    with transaction.atomic():
        get_usersessions_adapter().end_sessions(sessions)
