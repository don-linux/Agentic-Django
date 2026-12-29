"""
Security events of accounts: one log line each, with the account and no PII.

Sign-ins, failed sign-ins, lockouts and a user's own changes to their password or
addresses go to the `apps.users.security` logger; what staff change in the admin is
in its history. A line names the event and the account's public id, never an email
address, a password, an IP address or a token, so whoever reads the logs can follow
an attack on one account without learning who owns it.
See docs/security.md#security-events.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING
from typing import Literal

from allauth.account.signals import authentication_step_completed
from allauth.account.signals import email_added
from allauth.account.signals import email_changed
from allauth.account.signals import email_confirmed
from allauth.account.signals import email_removed
from allauth.account.signals import email_verification_code_rejected
from allauth.account.signals import password_changed
from allauth.account.signals import password_reset
from allauth.account.signals import password_reset_code_rejected
from allauth.account.signals import password_set
from allauth.account.signals import user_signed_up
from axes.signals import user_locked_out
from django.contrib.auth.signals import user_logged_in
from django.contrib.auth.signals import user_logged_out
from django.contrib.auth.signals import user_login_failed
from django.dispatch import receiver

from apps.users.selectors import user_public_id_by_email

if TYPE_CHECKING:
    import uuid
    from collections.abc import Mapping

    from allauth.account.models import EmailAddress
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.contrib.auth.models import AnonymousUser
    from django.dispatch import Signal
    from django.http import HttpRequest

logger = logging.getLogger("apps.users.security")


SecurityEvent = Literal[
    "login",
    "login_failed",
    "login_rate_limited",
    "admin_locked_out",
    "email_verification_code_rejected",
    "password_reset_code_rejected",
    "logout",
    "signup",
    "password_changed",
    "password_set",
    "password_reset",
    "email_added",
    "email_confirmed",
    "email_changed",
    "email_removed",
    "permission_denied",
    "reauthenticated",
    "current_password_rejected",
    "account_deleted",
]

# Failures are what an alert watches for; the rest is the audit trail.
_FAILURES: frozenset[SecurityEvent] = frozenset(
    {
        "login_failed",
        "login_rate_limited",
        "admin_locked_out",
        "email_verification_code_rejected",
        "password_reset_code_rejected",
        "current_password_rejected",
        "permission_denied",
    }
)


def log_security_event(event: SecurityEvent, *, user_id: uuid.UUID | None) -> None:
    """
    Log `event` for the account `user_id` (None: no account, or an unknown one).

    Only the event's name and a UUID reach the line, so nothing a client sent
    can forge or break a log line (CWE-117).
    """
    level = logging.WARNING if event in _FAILURES else logging.INFO
    account = str(user_id) if user_id else "-"
    logger.log(
        level,
        "Security event %s for user %s",
        event,
        account,
        extra={"security_event": event, "user_id": account},
    )


def credentials_user_id(credentials: Mapping[str, object]) -> uuid.UUID | None:
    """
    The public id of the account that sign-in `credentials` name, if any.

    allauth passes the address as `email`, the admin login as `username`.
    """
    email = credentials.get("email", credentials.get("username"))
    return user_public_id_by_email(email=email) if isinstance(email, str) else None


def public_id(user: AbstractBaseUser | AnonymousUser | None) -> uuid.UUID | None:
    # HttpRequest.user includes AnonymousUser, which has no public id.
    return getattr(user, "public_id", None)


# The signals that name their user and need nothing else.
_USER_EVENTS: dict[Signal, SecurityEvent] = {
    user_logged_in: "login",
    user_logged_out: "logout",
    user_signed_up: "signup",
    password_changed: "password_changed",
    password_set: "password_set",
    password_reset: "password_reset",
    password_reset_code_rejected: "password_reset_code_rejected",
    email_added: "email_added",
    email_changed: "email_changed",
    email_removed: "email_removed",
    email_verification_code_rejected: "email_verification_code_rejected",
}


@receiver(list(_USER_EVENTS))
def _on_user_event(
    *, signal: Signal, user: AbstractBaseUser | None, **_: object
) -> None:
    # None: a logout request from a client that was not signed in.
    if user is not None:
        log_security_event(_USER_EVENTS[signal], user_id=public_id(user))


@receiver(user_login_failed)
def _on_login_failed(
    *,
    credentials: Mapping[str, object],
    request: HttpRequest | None = None,
    **_: object,
) -> None:
    user_id = credentials_user_id(credentials)
    # A reauthentication is a login too: a wrong password there comes from whoever
    # holds the session, as at a password change.
    signed_in_id = public_id(getattr(request, "user", None))
    is_reauthentication = user_id is not None and user_id == signed_in_id
    log_security_event(
        "current_password_rejected" if is_reauthentication else "login_failed",
        user_id=user_id,
    )


@receiver(user_locked_out)
def _on_admin_locked_out(*, username: str | None, **_: object) -> None:
    user_id = user_public_id_by_email(email=username) if username else None
    log_security_event("admin_locked_out", user_id=user_id)


@receiver(authentication_step_completed)
def _on_authentication_step(
    *, user: AbstractBaseUser, reauthenticated: bool = False, **_: object
) -> None:
    # Every step of a login also sends this signal, and user_logged_in already
    # covers the login: only a reauthentication is logged here.
    if reauthenticated:
        log_security_event("reauthenticated", user_id=public_id(user))


@receiver(email_confirmed)
def _on_email_confirmed(*, email_address: EmailAddress, **_: object) -> None:
    log_security_event("email_confirmed", user_id=public_id(email_address.user))
