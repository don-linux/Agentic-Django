"""Production SMTP over TLS checks the provider's certificate (docs/email.md)."""

from __future__ import annotations

import ssl
from typing import TYPE_CHECKING

import pytest
from django.core.mail import EmailMessage

from core.tests.production_settings import load_production_settings
from core.tests.starttls_server import HOST
from core.tests.starttls_server import self_signed_certificate
from core.tests.starttls_server import starttls_smtp_server

if TYPE_CHECKING:
    from pathlib import Path

    from pytest_django.fixtures import Settings

CA_BUNDLE_VARIABLE = "SSL_CERT_FILE"
SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"


def _send(settings: Settings, *, host: str, port: int) -> int:
    settings.MAILERS = {
        "default": {
            "BACKEND": SMTP_BACKEND,
            "OPTIONS": {"host": host, "port": port, "use_tls": True, "timeout": 3},
        },
    }
    message = EmailMessage("Hello", "body", "a@example.com", ["b@example.com"])
    return message.send(using="default")


def test_a_server_whose_certificate_nobody_vouches_for_is_refused(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(CA_BUNDLE_VARIABLE, raising=False)
    cert, key = self_signed_certificate(tmp_path)

    with (
        starttls_smtp_server(cert, key) as (port, received),
        pytest.raises(ssl.SSLCertVerificationError),
    ):
        _send(settings, host=HOST, port=port)

    assert received == []


def test_a_server_with_a_certificate_the_system_trusts_gets_the_message(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cert, key = self_signed_certificate(tmp_path)
    monkeypatch.setenv(CA_BUNDLE_VARIABLE, str(cert))

    with starttls_smtp_server(cert, key) as (port, received):
        sent = _send(settings, host=HOST, port=port)

    assert sent == 1
    assert b"Subject: Hello" in received


def test_a_certificate_for_another_host_name_is_refused(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cert, key = self_signed_certificate(tmp_path)
    monkeypatch.setenv(CA_BUNDLE_VARIABLE, str(cert))

    with (
        starttls_smtp_server(cert, key) as (port, _),
        pytest.raises(ssl.SSLCertVerificationError),
    ):
        _send(settings, host="127.0.0.1", port=port)


def test_production_sends_through_django_s_smtp_backend() -> None:
    mailers = load_production_settings("MAILERS")["MAILERS"]

    assert mailers["default"]["BACKEND"] == SMTP_BACKEND
    assert mailers["admin-logging"]["BACKEND"] == SMTP_BACKEND


def test_ssl_alone_is_enough_to_choose_implicit_tls() -> None:
    # Django refuses use_tls and use_ssl together, and use_tls is on by default.
    mailers = load_production_settings(
        "MAILERS", env={"DJANGO_MAILER_USE_SSL": "true", "DJANGO_MAILER_PORT": "465"}
    )["MAILERS"]

    options = mailers["default"]["OPTIONS"]
    assert (options["use_ssl"], options["use_tls"]) == (True, False)
