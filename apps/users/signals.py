"""
Security events of accounts: one log line each, with the account and no PII.

Sign-ins, failed sign-ins, lockouts and changes to a password or an email
address go to the `apps.users.security` logger. A line names the event and the
account's public id, never an email address, a password, an IP address or a
token, so whoever reads the logs can follow an attack on one account without
learning who owns it. See docs/security.md#security-events.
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

from apps.users.selectors import user_public_id_by_email
from core.access_denied import access_denied

if TYPE_CHECKING:
    import uuid
    from collections.abc import Mapping

    from allauth.account.models import EmailAddress
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.contrib.auth.models import AnonymousUser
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
    "unverified_account_anonymized",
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
    if not isinstance(email, str):
        return None
    return user_public_id_by_email(email=email)


def _public_id(
    user: AbstractBaseUser | AnonymousUser | None,
) -> uuid.UUID | None:
    # HttpRequest.user includes AnonymousUser, which has no public id.
    return getattr(user, "public_id", None)


def _on_login(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("login", user_id=_public_id(user))


def _on_logout(*, user: AbstractBaseUser | None, **_: object) -> None:
    log_security_event("logout", user_id=_public_id(user))


def _on_login_failed(*, credentials: Mapping[str, object], **_: object) -> None:
    log_security_event("login_failed", user_id=credentials_user_id(credentials))


def _on_admin_locked_out(*, username: str | None, **_: object) -> None:
    user_id = user_public_id_by_email(email=username) if username else None
    log_security_event("admin_locked_out", user_id=user_id)


def _on_email_verification_code_rejected(
    *, user: AbstractBaseUser, **_: object
) -> None:
    log_security_event("email_verification_code_rejected", user_id=_public_id(user))


def _on_password_reset_code_rejected(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("password_reset_code_rejected", user_id=_public_id(user))


def _on_authentication_step(
    *, user: AbstractBaseUser, reauthenticated: bool = False, **_: object
) -> None:
    # Every step of a login also sends this signal, and user_logged_in already
    # covers the login: only a reauthentication is logged here.
    if reauthenticated:
        log_security_event("reauthenticated", user_id=_public_id(user))


def _on_signup(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("signup", user_id=_public_id(user))


def _on_password_changed(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("password_changed", user_id=_public_id(user))


def _on_password_set(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("password_set", user_id=_public_id(user))


def _on_password_reset(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("password_reset", user_id=_public_id(user))


def _on_email_added(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("email_added", user_id=_public_id(user))


def _on_email_confirmed(*, email_address: EmailAddress, **_: object) -> None:
    log_security_event("email_confirmed", user_id=_public_id(email_address.user))


def _on_email_changed(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("email_changed", user_id=_public_id(user))


def _on_email_removed(*, user: AbstractBaseUser, **_: object) -> None:
    log_security_event("email_removed", user_id=_public_id(user))


def _on_access_denied(*, request: HttpRequest, **_: object) -> None:
    log_security_event(
        "permission_denied", user_id=_public_id(getattr(request, "user", None))
    )


def connect_receivers() -> None:
    """Connect the receivers above (UsersConfig.ready); the uids make it idempotent."""
    user_logged_in.connect(_on_login, dispatch_uid="security_event_login")
    access_denied.connect(
        _on_access_denied, dispatch_uid="security_event_permission_denied"
    )
    user_logged_out.connect(_on_logout, dispatch_uid="security_event_logout")
    authentication_step_completed.connect(
        _on_authentication_step, dispatch_uid="security_event_reauthenticated"
    )
    user_login_failed.connect(
        _on_login_failed, dispatch_uid="security_event_login_failed"
    )
    user_locked_out.connect(
        _on_admin_locked_out, dispatch_uid="security_event_admin_locked_out"
    )
    email_verification_code_rejected.connect(
        _on_email_verification_code_rejected,
        dispatch_uid="security_event_email_verification_code_rejected",
    )
    password_reset_code_rejected.connect(
        _on_password_reset_code_rejected,
        dispatch_uid="security_event_password_reset_code_rejected",
    )
    user_signed_up.connect(_on_signup, dispatch_uid="security_event_signup")
    password_changed.connect(
        _on_password_changed, dispatch_uid="security_event_password_changed"
    )
    password_set.connect(_on_password_set, dispatch_uid="security_event_password_set")
    password_reset.connect(
        _on_password_reset, dispatch_uid="security_event_password_reset"
    )
    email_added.connect(_on_email_added, dispatch_uid="security_event_email_added")
    email_confirmed.connect(
        _on_email_confirmed, dispatch_uid="security_event_email_confirmed"
    )
    email_changed.connect(
        _on_email_changed, dispatch_uid="security_event_email_changed"
    )
    email_removed.connect(
        _on_email_removed, dispatch_uid="security_event_email_removed"
    )
