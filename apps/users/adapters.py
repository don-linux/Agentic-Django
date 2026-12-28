from __future__ import annotations

import dataclasses
import logging
import secrets
import typing
from email.utils import make_msgid
from email.utils import parseaddr
from typing import override

from allauth.account import app_settings as account_settings
from allauth.account.adapter import DefaultAccountAdapter
from allauth.headless.adapter import DefaultHeadlessAdapter
from allauth.idp.oidc.adapter import DefaultOIDCAdapter
from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from django.core.validators import MaxLengthValidator
from django.utils.crypto import get_random_string

from apps.users.managers import UserManager
from apps.users.signals import credentials_user_id
from apps.users.signals import log_security_event

if typing.TYPE_CHECKING:
    from collections.abc import Callable

    from django.contrib.auth.base_user import AbstractBaseUser
    from django.core.mail import EmailMessage
    from django.http import HttpRequest


logger = logging.getLogger(__name__)

# allauth mounts its phone routes whether or not a project stores phone numbers.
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
    def is_open_for_signup(self, request: HttpRequest) -> bool:
        return settings.SIGNUP_OPEN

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
        if user is None or user.is_active:
            return user
        self.pre_authenticate(request, **credentials)
        return None

    @override
    def send_account_already_exists_mail(self, email: str) -> None:
        # A signup with an address that has an account creates nothing, so
        # without this it skips the password hash a new account costs and
        # answers several times faster: a timing oracle that undoes
        # enumeration prevention. One throwaway hash evens the two branches,
        # as allauth's login backend does for an unknown address. See
        # docs/auth/threat-model.md#signup.
        make_password(get_random_string(32))
        super().send_account_already_exists_mail(email)

    # Phone support is off: the template stores no phone numbers. Refusing the
    # number in the form makes POST /account/phone a 400; every other phone
    # route then finds no phone and no pending flow (200 with [] or 409).
    # set_phone, set_phone_verified and send_verification_code_sms are
    # unreachable once clean_phone refuses.
    @override
    def clean_phone(self, phone: str) -> str:
        raise ValidationError(_PHONE_DISABLED, code="phone_not_supported")

    @override
    def get_phone(self, user: AbstractBaseUser) -> tuple[str, bool] | None:
        return None

    @override
    def get_user_by_phone(self, phone: str) -> AbstractBaseUser | None:
        return None

    @override
    def set_phone(self, user: AbstractBaseUser, phone: str, verified: bool) -> None:
        raise NotImplementedError(_PHONE_DISABLED)

    @override
    def set_phone_verified(self, user: AbstractBaseUser, phone: str) -> None:
        raise NotImplementedError(_PHONE_DISABLED)

    @override
    def send_verification_code_sms(
        self, user: AbstractBaseUser, phone: str, code: str, **kwargs: object
    ) -> None:
        raise NotImplementedError(_PHONE_DISABLED)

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
        context = {
            # Defaults for base_message.txt; a value allauth already put in the
            # context wins. See docs/email.md#how-it-works.
            "email_signature_name": settings.EMAIL_SIGNATURE_NAME,
            "frontend_url": settings.FRONTEND_URL,
            **context,
        }
        try:
            super().send_mail(template_prefix, email, context)
        except OSError as error:
            _log_send_failure(template_prefix, error)


class HeadlessUser(typing.Protocol):
    """The part of allauth's runtime-built user dataclass read here."""

    id: str | None


class HeadlessAdapter(DefaultHeadlessAdapter):
    """
    allauth headless payloads identify the user by its public UUID, never the pk.

    See docs/api.md#representation.
    """

    ID_DESCRIPTION = "The public user ID (UUID)."
    ID_EXAMPLE = "0196f0c8-5b8e-7c1a-9d2e-3f4a5b6c7d8e"

    @override
    def get_user_dataclass(self) -> type:
        fields: list[tuple[str, object, object]] = []
        # allauth does not annotate it: declared here, so the call is typed.
        allauth_dataclass: Callable[[], type] = super().get_user_dataclass
        for field in dataclasses.fields(allauth_dataclass()):
            if field.name == "id":
                metadata = {
                    "description": self.ID_DESCRIPTION,
                    "example": self.ID_EXAMPLE,
                }
                fields.append(("id", str | None, dataclasses.field(metadata=metadata)))
            else:
                fields.append(
                    (
                        field.name,
                        field.type,
                        dataclasses.field(metadata=field.metadata),
                    ),
                )
        return dataclasses.make_dataclass("User", fields)

    @override
    def user_as_dataclass(self, user: AbstractBaseUser) -> HeadlessUser:
        # DefaultHeadlessAdapter types `user` as AbstractBaseUser. Narrowing the
        # parameter to User is an incompatible override.
        data = super().user_as_dataclass(user)
        public_id = getattr(user, "public_id", None)
        with_public_id: HeadlessUser = dataclasses.replace(
            data, id=str(public_id) if user.pk else None
        )
        return with_public_id


class OIDCAdapter(DefaultOIDCAdapter):
    """allauth's OAuth provider for other servers (docs/clients.md#another-server)."""

    @override
    def generate_client_secret(self) -> str:
        # allauth's has characters such as % and $: OAuth libraries that URL-encode
        # the secret get a 401, and an .env file changes it.
        return secrets.token_urlsafe(32)
