"""
The production guards bound to values that pass, shared by the settings tests.

Call one with keyword arguments to change a value: secrets_guard(admin_url="admin/").
"""

from __future__ import annotations

from functools import partial
from typing import Any

from config.settings.guards import SMTP_BACKEND
from config.settings.guards import assert_production_email
from config.settings.guards import assert_production_secrets

STRONG_KEY = "tests-only-Kq8vN2xR7mPz4wLs9TjB6yHc3FdG5aUe1oIk0nMbVlXrQ"
FAKE_DSN = "https://public@o0.ingest.sentry.invalid/1"

secrets_guard = partial(
    assert_production_secrets,
    secret_key=STRONG_KEY,
    secret_key_fallbacks=[],
    admin_url="staff-7f3k/",
    db_password="a-real-db-password",
)


def smtp_mailers(**options: object) -> dict[str, Any]:
    base = {"host": "smtp.postmarkapp.com", "use_tls": True, "use_ssl": False}
    return {"default": {"BACKEND": SMTP_BACKEND, "OPTIONS": {**base, **options}}}


email_guard = partial(
    assert_production_email,
    mailers=smtp_mailers(),
    default_from_email="Acme <noreply@acme.invalid>",
    frontend_url="https://app.acme.invalid",
)
