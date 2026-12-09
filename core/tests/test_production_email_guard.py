from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.guards import SMTP_BACKEND
from core.tests.guard_values import _smtp
from core.tests.guard_values import email_guard
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings

if TYPE_CHECKING:
    from config.settings.shapes import Mailer


def test_real_values_pass() -> None:
    email_guard()


@pytest.mark.parametrize("host", ["localhost"])
def test_a_loopback_mail_host_is_refused(host: str) -> None:
    # In the container, loopback is the container itself: nothing answers SMTP.
    with pytest.raises(ImproperlyConfigured, match="DJANGO_MAILER_HOST"):
        email_guard(mailers=_smtp(host=host))


def test_implicit_tls_passes() -> None:
    email_guard(mailers=_smtp(use_tls=False, use_ssl=True))


def test_production_refuses_plain_smtp() -> None:
    # DJANGO_MAILER_USE_TLS defaults to True; turning it off without SSL is
    # plain text, whatever the host.
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings("MAILERS", env={"DJANGO_MAILER_USE_TLS": "False"})

    assert "must be encrypted" in excinfo.value.stderr


def test_a_relay_on_the_host_and_anymail_pass() -> None:
    email_guard(mailers=_smtp(host="host.docker.internal"))
    anymail: dict[str, Mailer] = {
        "default": {"BACKEND": "anymail.backends.postmark.EmailBackend"}
    }
    email_guard(mailers=anymail)


# One row per check and input class. The other example domains take the same
# is_placeholder_host (test_production_operator_guards.py and
# test_production_rejects_example_org_from_and_frontend below), the backends
# that send nothing fail the same backend check, and an empty from address is
# test_production_rejects_empty_from_email.
@pytest.mark.parametrize(
    ("overrides", "variable"),
    [
        ({"mailers": _smtp(host="")}, "DJANGO_MAILER_HOST"),
        # An SMTP mailer without OPTIONS has no host either.
        ({"mailers": {"default": {"BACKEND": SMTP_BACKEND}}}, "DJANGO_MAILER_HOST"),
        # No default mailer sends nothing.
        ({"mailers": {}}, "MAILERS"),
        ({"mailers": _smtp(use_ssl=True)}, "cannot both be True"),
        ({"mailers": _smtp(use_tls=False)}, "must be encrypted"),
        (
            {
                "mailers": {
                    "default": {
                        "BACKEND": "django.core.mail.backends.console.EmailBackend"
                    }
                }
            },
            "MAILERS",
        ),
        ({"frontend_url": "https://app.example.com"}, "FRONTEND_URL"),
        ({"frontend_url": ""}, "FRONTEND_URL"),
    ],
)
def test_example_or_broken_values_are_rejected(
    overrides: dict[str, Any],
    variable: str,
) -> None:
    with pytest.raises(ImproperlyConfigured, match=variable):
        email_guard(**overrides)


def test_production_module_calls_the_email_guard() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings("MAILERS", env={"FRONTEND_URL": None})

    assert "FRONTEND_URL" in excinfo.value.stderr


def test_production_rejects_empty_from_email() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DEFAULT_FROM_EMAIL",
            env={"DJANGO_DEFAULT_FROM_EMAIL": ""},
        )
    assert "DJANGO_DEFAULT_FROM_EMAIL" in excinfo.value.stderr


def test_production_rejects_example_org_from_and_frontend() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DEFAULT_FROM_EMAIL",
            env={
                "DJANGO_DEFAULT_FROM_EMAIL": "Project <noreply@example.org>",
                "DJANGO_MAILER_HOST": "smtp.example.org",
                "FRONTEND_URL": "https://app.example.org",
            },
        )
    stderr = excinfo.value.stderr
    assert "DJANGO_DEFAULT_FROM_EMAIL" in stderr
    assert "FRONTEND_URL" in stderr
    assert "DJANGO_MAILER_HOST" in stderr
