"""Account emails use the shared identity settings in every environment."""

from __future__ import annotations

import logging
import smtplib
import ssl
from http import HTTPStatus
from typing import Any

import pytest
from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.test import Client

from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD
from core.tests.production_settings import load_production_settings
from core.tests.production_settings import run_python

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESEND_URL = "/_allauth/app/v1/auth/email/verify/resend"
LOGIN_URL = "/_allauth/app/v1/auth/login"
# production.py reads DJANGO_MAILER_TIMEOUT, in seconds.
DEFAULT_MAILER_TIMEOUT = 10
CUSTOM_MAILER_TIMEOUT = 3


def test_production_reads_the_mailer_timeout_from_env() -> None:
    default = load_production_settings("MAILERS")["MAILERS"]["default"]["OPTIONS"]
    custom = load_production_settings(
        "MAILERS",
        env={"DJANGO_MAILER_TIMEOUT": str(CUSTOM_MAILER_TIMEOUT)},
    )["MAILERS"]["default"]["OPTIONS"]

    assert default["timeout"] == DEFAULT_MAILER_TIMEOUT
    assert custom["timeout"] == CUSTOM_MAILER_TIMEOUT


@pytest.mark.parametrize(
    ("env", "prefix"),
    [
        ({}, "[Project] "),
        ({"DJANGO_EMAIL_SUBJECT_PREFIX": "[Acme] "}, "[Acme] "),
    ],
    ids=["default", "set by the operator"],
)
def test_production_account_emails_carry_the_operators_subject_prefix(
    env: dict[str, str | None], prefix: str
) -> None:
    code = (
        "import django\n"
        "django.setup()\n"
        "from allauth.account.adapter import get_adapter\n"
        "print(get_adapter().format_email_subject('Your verification code'))\n"
    )

    result = run_python(
        code,
        env={"DJANGO_SETTINGS_MODULE": "config.settings.production", **env},
    )

    assert result.stdout.splitlines()[-1] == f"{prefix}Your verification code"


def _pending(payload: dict[str, Any], flow_id: str) -> bool:
    # A parsed JSON body (response.json()), so its values are untyped.
    flows = payload["data"]["flows"]
    return any(flow["id"] == flow_id and flow.get("is_pending") for flow in flows)


@pytest.fixture
def smtp_down(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(_backend: EmailBackend, _messages: object) -> int:
        msg = "Connection unexpectedly closed"
        raise smtplib.SMTPServerDisconnected(msg)

    monkeypatch.setattr(EmailBackend, "send_messages", fail)


def _signup(client: Client, email: str = "smtp@example.com") -> dict:
    response = client.post(
        SIGNUP_URL,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    return response.json()


@pytest.mark.usefixtures("smtp_down")
def test_signup_survives_an_smtp_failure(
    caplog: pytest.LogCaptureFixture,
    client: Client,
) -> None:
    with caplog.at_level(logging.ERROR, logger="apps.users.adapters"):
        payload = _signup(client)

    assert _pending(payload, "verify_email")
    assert User.objects.filter(email="smtp@example.com").exists()
    assert "Could not send" in caplog.text
    assert "account/email/" in caplog.text


@pytest.mark.usefixtures("smtp_down")
def test_password_reset_survives_an_smtp_failure(
    caplog: pytest.LogCaptureFixture,
    client: Client,
) -> None:
    user = UserFactory.create(email="reset-smtp@example.com", password=PASSWORD)
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=True
    )

    with caplog.at_level(logging.ERROR, logger="apps.users.adapters"):
        response = client.post(
            RESET_REQUEST_URL, {"email": user.email}, content_type="application/json"
        )

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert _pending(response.json(), "password_reset_by_code")
    assert "Could not send" in caplog.text


def test_an_smtp_failure_log_leaves_out_the_recipient(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    client: Client,
) -> None:
    def refuse(_backend: EmailBackend, messages: list[mail.EmailMessage]) -> int:
        raise smtplib.SMTPRecipientsRefused(
            dict.fromkeys(messages[0].to, (550, b"mailbox unavailable"))
        )

    monkeypatch.setattr(EmailBackend, "send_messages", refuse)

    with caplog.at_level(logging.ERROR, logger="apps.users.adapters"):
        _signup(client)

    assert "Could not send" in caplog.text
    assert "SMTPRecipientsRefused" in caplog.text
    assert "smtp@example.com" not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_a_certificate_the_system_does_not_trust_does_not_fail_the_request(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    client: Client,
) -> None:
    # An OSError that is not an SMTPException: a provider whose certificate
    # nobody vouches for (docs/email.md#how-it-works).
    def untrusted(_backend: EmailBackend, _messages: object) -> int:
        msg = "certificate verify failed: self-signed certificate"
        raise ssl.SSLCertVerificationError(msg)

    monkeypatch.setattr(EmailBackend, "send_messages", untrusted)

    with caplog.at_level(logging.ERROR, logger="apps.users.adapters"):
        payload = _signup(client)

    assert _pending(payload, "verify_email")
    assert "SSLCertVerificationError" in caplog.text
    assert "self-signed" not in caplog.text


def test_account_emails_are_marked_automatic_and_named_after_the_sender() -> None:
    response = Client().post(
        SIGNUP_URL,
        {"email": "headers@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED

    (message,) = mail.outbox
    headers = message.message()
    assert headers["Auto-Submitted"] == "auto-generated"
    assert headers["Message-ID"].endswith("@example.com>")


def test_an_email_can_be_sent_outside_a_request() -> None:
    # As docs/email.md#your-own-email says a command or a task does.
    get_adapter().send_mail("account/email/password_changed", "command@example.com", {})

    (message,) = mail.outbox
    assert message.to == ["command@example.com"]
    assert message.subject.startswith("[Project] ")
    assert str(message.body).endswith("Project\nhttp://localhost:3000")


@pytest.mark.usefixtures("no_email_rate_limits")
def test_verification_code_can_be_resent(
    monkeypatch: pytest.MonkeyPatch,
    client: Client,
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(EmailBackend, "send_messages", lambda _backend, _messages: 0)
        token = _signup(client)["meta"]["session_token"]

    response = client.post(RESEND_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.OK
    assert len(mail.outbox) == 1


@pytest.mark.usefixtures("no_email_rate_limits")
def test_resends_are_capped_and_login_starts_a_new_flow() -> None:
    client = Client()
    token = _signup(client, "capped@example.com")["meta"]["session_token"]

    statuses = [
        client.post(RESEND_URL, HTTP_X_SESSION_TOKEN=token).status_code
        for _ in range(3)
    ]
    login = Client().post(
        LOGIN_URL,
        {"email": "capped@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert statuses == [HTTPStatus.OK, HTTPStatus.OK, HTTPStatus.CONFLICT]
    assert login.status_code == HTTPStatus.UNAUTHORIZED
    assert _pending(login.json(), "verify_email")
    # The signup, each resend that was accepted, and the new login flow.
    assert len(mail.outbox) == 1 + statuses.count(HTTPStatus.OK) + 1
