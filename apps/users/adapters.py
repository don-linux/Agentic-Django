from __future__ import annotations

import logging
import secrets
import typing
from email.utils import make_msgid, parseaddr
from typing import override

from allauth.account import app_settings as account_settings
from allauth.account.adapter import DefaultAccountAdapter
from allauth.headless.adapter import DefaultHeadlessAdapter
from allauth.idp.oidc.adapter import DefaultOIDCAdapter
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import EmailValidator, MaxLengthValidator
from django.db import transaction

from apps.users.managers import UserManager
from apps.users.selectors import user_lock
from apps.users.signals import credentials_user_id, log_security_event, public_id

if typing.TYPE_CHECKING:
    from allauth.account.models import EmailAddress
    from django.contrib.auth.base_user import AbstractBaseUser
    from django.core.mail import EmailMessage
    from django.http import HttpRequest


logger = logging.getLogger(__name__)

_PHONE_DISABLED = (
    "Phone numbers are not enabled in this template; see docs/auth/README.md#phone."
)


def _log_send_failure(template_prefix: str, error: OSError) -> None:
    """
    Log the error class only, never the traceback or the message.

    The traceback of SMTPRecipientsRefused holds the address, and the body of the
    email holds the code.
    """
    logger.error("Could not send %s email: %s", template_prefix, type(error).__name__)


class AccountAdapter(DefaultAccountAdapter):
    @override
    def clean_email(self, email: str) -> str:
        # The key User.save() stores, for signup, adding an email and a password
        # reset. A password login does not call this: allauth's backend only
        # lowercases the address it looks up.
        email = UserManager.normalize_email(super().clean_email(email))
        # allauth saves a longer address cut to the column's length, 254 like
        # the longest address SMTP delivers (RFC 5321, 4.5.3.1.3): the account and
        # its code would go to an address nobody typed. Refused instead.
        MaxLengthValidator(account_settings.EMAIL_MAX_LENGTH)(email)
        # Django's validator lets a Turkish i, dotted or dotless, through, which its
        # SMTP backend then refuses to send to: a 500.
        if not email.rpartition("@")[0].isascii():
            raise ValidationError(EmailValidator.message, code="invalid")
        return email

    @override
    def pre_authenticate(self, request: HttpRequest, **credentials: object) -> None:
        # allauth refuses a rate-limited login here, before any backend runs, so
        # Django's user_login_failed never fires for it: the refusal is logged
        # here (docs/security.md#security-events).
        try:
            super().pre_authenticate(request, **credentials)
        except ValidationError:
            log_security_event(
                "login_rate_limited",
                user_id=credentials_user_id(credentials),
            )
            raise

    @override
    def authenticate(
        self, request: HttpRequest, **credentials: object
    ) -> AbstractBaseUser | None:
        # allauth returns a deactivated account whose password matches, and its
        # login then answers 401 instead of the 400 email_password_mismatch of a
        # wrong password: an oracle for a deactivated account's password, which
        # OWASP's authentication guidance asks to answer like any failure. None
        # gives that answer. allauth hands back the failed-login allowance it
        # took for a match; pre_authenticate takes it again, so the attempt
        # counts like a wrong password (docs/auth/threat-model.md, T6).
        user = super().authenticate(request, **credentials)
        if user is None:
            return None
        # Checking the password takes long enough for another request to deactivate or
        # erase the account.
        user.refresh_from_db(fields=["is_active"])
        if user.is_active:
            return user
        self.pre_authenticate(request, **credentials)
        return None

    @override
    def set_password(self, user: AbstractBaseUser, password: str) -> None:
        # allauth saves every column of a user it read before hashing: a deactivation
        # or an erasure in between would be undone.
        user.set_password(password)
        with transaction.atomic():
            user_lock(user=user)
            user.save(update_fields=["password"])

    @override
    def confirm_email(self, request: HttpRequest, email_address: EmailAddress) -> bool:
        # A signup code asked for before staff deactivated the account, or corrected its
        # address: allauth has no row for the old address then, and would add it back.
        with transaction.atomic():
            user_lock(user=email_address.user)
            if not email_address.pk and not request.user.is_authenticated:
                raise PermissionDenied
            return super().confirm_email(request, email_address)

    # The template stores no phone numbers, but allauth mounts its phone routes: these
    # two answer them with a 400 and an empty list, not a 500.
    @override
    def clean_phone(self, phone: str) -> str:
        raise ValidationError(_PHONE_DISABLED, code="phone_not_supported")

    @override
    def get_phone(self, user: AbstractBaseUser) -> tuple[str, bool] | None:
        return None

    @override
    def render_mail(
        self,
        template_prefix: str,
        email: str | list[str],
        context: dict[str, object],
        headers: dict[str, str] | None = None,
    ) -> EmailMessage:
        # Auto-Submitted: auto-generated (RFC 3834, 5) tells autoresponders not to
        # answer. Django names the Message-ID after the host, which in a
        # container is its random id: the From domain is a real domain instead
        # (RFC 5322, 3.6.4). See docs/email.md#how-it-works.
        sender_domain = parseaddr(self.get_from_email())[1].rpartition("@")[2]
        headers = {
            "Auto-Submitted": "auto-generated",
            "Message-ID": make_msgid(domain=sender_domain),
            **(headers or {}),
        }
        context = {
            # What base_message.txt needs on every email.
            "email_signature_name": settings.EMAIL_SIGNATURE_NAME,
            "frontend_url": settings.FRONTEND_URL,
            **context,
        }
        return super().render_mail(template_prefix, email, context, headers)

    @override
    def send_mail(
        self,
        template_prefix: str,
        email: str,
        context: dict[str, object],
    ) -> None:
        # A failed send is logged, not raised: the row already exists, so a 500 would
        # claim the action failed. Only transport errors are caught: smtplib's
        # SMTPException is an OSError, like a refused connection, a timeout or a
        # certificate the system does not trust. See docs/email.md#how-it-works.
        #
        # Not super(): it reads the current request for the site's name, which no
        # template here prints, so it fails in a command or a task.
        try:
            self.render_mail(template_prefix, email, {"email": email, **context}).send()
        except OSError as error:
            _log_send_failure(template_prefix, error)


class HeadlessAdapter(DefaultHeadlessAdapter):
    """
    allauth headless payloads identify the user by its public UUID, never the pk.

    See docs/api.md#representation.
    """

    @override
    def serialize_user(self, user: AbstractBaseUser) -> dict[str, object]:
        data: dict[str, object] = super().serialize_user(user)
        # A signup that is not saved yet has no id.
        if user.pk:
            data["id"] = str(public_id(user))
        return data


class OIDCAdapter(DefaultOIDCAdapter):
    """allauth's OAuth provider for other servers (docs/clients.md#another-server)."""

    @override
    def generate_client_secret(self) -> str:
        # allauth's has characters such as % and $: OAuth libraries that URL-encode
        # the secret get a 401, and an .env file changes it.
        return secrets.token_urlsafe(32)
