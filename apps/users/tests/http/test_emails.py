"""Account emails use the shared identity settings in every environment."""

from __future__ import annotations

import logging
import smtplib
import ssl
from http import HTTPStatus
from typing import Any

import pytest
from allauth.account.adapter import get_adapter
from django.core import mail
from django.core.mail.backends.locmem import EmailBackend
from django.template import TemplateSyntaxError
from django.test import Client

from apps.users.models import User
from core.tests.accounts import post_login
from core.tests.credentials import PASSWORD
from core.tests.production_settings import load_production_settings

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESEND_URL = "/_allauth/app/v1/auth/email/verify/resend"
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
def test_production_reads_the_subject_prefix_of_account_emails(
    env: dict[str, str | None], prefix: str
) -> None:
    settings = load_production_settings("ACCOUNT_EMAIL_SUBJECT_PREFIX", env=env)

    assert settings["ACCOUNT_EMAIL_SUBJECT_PREFIX"] == prefix


def _pending(payload: dict[str, Any], flow_id: str) -> bool:
    # A parsed JSON body (response.json()), so its values are untyped.
    flows = payload["data"]["flows"]
    return any(flow["id"] == flow_id and flow.get("is_pending") for flow in flows)


def _signup(client: Client, email: str = "smtp@example.com") -> dict:
    response = client.post(
        SIGNUP_URL,
        {"email": email, "password": PASSWORD},
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    return response.json()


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
        payload = _signup(client)

    # The account stands, waiting for its code; the log says which email it lost.
    assert _pending(payload, "verify_email")
    assert User.objects.filter(email="smtp@example.com").exists()
    assert "Could not send account/email/" in caplog.text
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


def test_a_broken_email_template_is_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
    client: Client,
) -> None:
    def boom(*_args: object, **_kwargs: object) -> None:
        msg = "broken template"
        raise TemplateSyntaxError(msg)

    monkeypatch.setattr(
        "allauth.account.adapter.DefaultAccountAdapter.render_mail", boom
    )

    with pytest.raises(TemplateSyntaxError, match="broken template"):
        client.post(
            SIGNUP_URL,
            {"email": "broken-template@example.com", "password": PASSWORD},
            content_type="application/json",
        )


def test_an_email_can_be_sent_outside_a_request() -> None:
    # As docs/email.md#your-own-email says a command or a task does.
    get_adapter().send_mail("account/email/password_changed", "command@example.com", {})

    (message,) = mail.outbox
    assert message.to == ["command@example.com"]
    assert message.subject.startswith("[Project] ")
    assert str(message.body).endswith("Project\nhttp://localhost:3000")


@pytest.mark.usefixtures("no_email_rate_limits")
def test_resends_are_capped_and_login_starts_a_new_flow() -> None:
    client = Client()
    token = _signup(client, "capped@example.com")["meta"]["session_token"]

    statuses = [
        client.post(RESEND_URL, HTTP_X_SESSION_TOKEN=token).status_code
        for _ in range(3)
    ]
    login = post_login("capped@example.com", PASSWORD)

    assert statuses == [HTTPStatus.OK, HTTPStatus.OK, HTTPStatus.CONFLICT]
    assert login.status_code == HTTPStatus.UNAUTHORIZED
    assert _pending(login.json(), "verify_email")
    # The signup, each resend that was accepted, and the new login flow.
    assert len(mail.outbox) == 1 + statuses.count(HTTPStatus.OK) + 1
