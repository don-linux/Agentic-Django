"""
A verified address is taken back from the accounts that only claimed it.

allauth sends email_confirmed once an address is verified, through a code, a
link or a password reset. The receiver anonymizes the unused accounts that
signed up with it (services.email_release_unverified_claims).
See docs/auth/threat-model.md#squatted-addresses.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from allauth.account.signals import email_confirmed

from apps.users.services import email_release_unverified_claims
from apps.users.signals import log_security_event

if TYPE_CHECKING:
    from allauth.account.models import EmailAddress


def _on_email_confirmed(*, email_address: EmailAddress, **_: object) -> None:
    for user in email_release_unverified_claims(email=email_address.email):
        log_security_event("unverified_account_anonymized", user_id=user.public_id)


def connect_receivers() -> None:
    """Connect the receiver above (UsersConfig.ready); the uid makes it idempotent."""
    email_confirmed.connect(
        _on_email_confirmed, dispatch_uid="release_unverified_claims"
    )
