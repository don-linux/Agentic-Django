"""The email sent to DJANGO_ADMINS about a 500 carries no credential.

The report holds the request: headers, cookies and the traceback. See
docs/security.md#exception-reports.
"""

from __future__ import annotations

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.adapter import DefaultAccountAdapter
from django.core import mail
from django.test import Client
from django.utils.log import AdminEmailHandler

from core.logging import SkipFailedProbes
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

SESSION_COOKIE = "session-cookie-value"
BROKER_PASSWORD = "tests-only-broker-password"
SENTRY_KEY = "testsonlysentrypublickey"
NEW_PASSWORD = f"{PASSWORD}-changed"


def test_a_server_error_report_leaves_out_every_credential(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
) -> None:
    settings.ADMINS = ["ops@example.com"]
    # The report lists the settings too. Django's own filter shows these two, so
    # they also prove that the project's filter is the one in use.
    settings.CELERY_BROKER_URL = f"redis://:{BROKER_PASSWORD}@valkey:6379/1"
    settings.SENTRY_DSN = f"https://{SENTRY_KEY}@o0.ingest.sentry.invalid/1"

    def boom(*_args: object, **_kwargs: object) -> None:
        msg = "not a transport error"
        raise RuntimeError(msg)

    session_token = log_in(verified_user("report@example.com"))
    monkeypatch.setattr(DefaultAccountAdapter, "render_mail", boom)
    client = Client(raise_request_exception=False)
    client.cookies["sessionid"] = SESSION_COOKIE
    # As production.py configures it.
    handler, logger = AdminEmailHandler(), logging.getLogger("django.request")
    logger.addHandler(handler)

    # The notice of a password change goes through the adapter that now fails.
    response = client.post(
        "/_allauth/app/v1/account/password/change",
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
        headers={"X-Session-Token": session_token, "Authorization": "Bearer abc"},
    )
    logger.removeHandler(handler)

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    [report] = [m for m in mail.outbox if "ops@example.com" in m.to]
    assert "RuntimeError" in report.body
    for secret in (
        session_token,
        SESSION_COOKIE,
        PASSWORD,
        NEW_PASSWORD,
        "Bearer abc",
        BROKER_PASSWORD,
        SENTRY_KEY,
    ):
        assert secret not in report.body


@pytest.mark.usefixtures("valkey_outage")
def test_a_failed_health_probe_sends_no_email(
    settings: Settings, caplog: pytest.LogCaptureFixture
) -> None:
    settings.ADMINS = ["ops@example.com"]
    handler, logger = AdminEmailHandler(), logging.getLogger("django.request")
    handler.addFilter(SkipFailedProbes())
    logger.addHandler(handler)

    response = Client().get("/health/")
    logger.removeHandler(handler)

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert not mail.outbox
    assert "Service Unavailable: /health/" in caplog.messages
