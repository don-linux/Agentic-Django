"""
Account notifications allauth does not send itself.

With ACCOUNT_EMAIL_NOTIFICATIONS on, allauth tells the account's address about
a password change, set or reset, a new primary address and a removed one. It
says nothing when an address is added (with codes, once its code is verified),
yet a verified secondary address can sign in and reset the password. The
receiver below tells the primary address.
See docs/auth/threat-model.md#email-change.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from allauth.account.adapter import get_adapter
from allauth.account.signals import email_added

if TYPE_CHECKING:
    from allauth.account.models import EmailAddress
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.http import HttpRequest


def _on_email_added(
    *,
    request: HttpRequest,
    user: AbstractBaseUser,
    email_address: EmailAddress,
    **_: object,
) -> None:
    # send_notification_mail writes to the primary address, which the new one
    # is not yet, and does nothing while ACCOUNT_EMAIL_NOTIFICATIONS is off.
    get_adapter(request).send_notification_mail(
        "account/email/email_added",
        user,
        {"added_email": email_address.email},
    )


def connect_receivers() -> None:
    """Connect the receiver above (UsersConfig.ready); the uid makes it idempotent."""
    email_added.connect(_on_email_added, dispatch_uid="notification_email_added")
