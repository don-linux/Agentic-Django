from __future__ import annotations

from typing import TYPE_CHECKING

from django.views.debug import get_default_exception_reporter_filter

from core.debug import SafeExceptionReporterFilter

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

VALKEY_SECRET = "tests-only-valkey-secret"
BROKER_URL = f"redis://:{VALKEY_SECRET}@valkey:6379/1"
LOCATION = "redis://valkey:6379/0"
SENTRY_KEY = "testsonlysentrypublickey"
SENTRY_DSN = f"https://{SENTRY_KEY}@o0.ingest.sentry.invalid/1"


def test_the_project_filter_is_the_default() -> None:
    default = get_default_exception_reporter_filter()

    assert isinstance(default, SafeExceptionReporterFilter)


def test_cache_options_hide_the_password_and_keep_the_location() -> None:
    cleansed = SafeExceptionReporterFilter().cleanse_setting(
        "CACHES",
        {"default": {"LOCATION": LOCATION, "OPTIONS": {"password": VALKEY_SECRET}}},
    )

    assert cleansed["default"]["LOCATION"] == LOCATION
    # Lowercase, as build_valkey_cache writes it: the match ignores case.
    assert VALKEY_SECRET not in repr(cleansed)


def test_safe_settings_never_contain_the_valkey_password(settings: Settings) -> None:
    settings.VALKEY_PASSWORD = VALKEY_SECRET
    settings.CELERY_BROKER_URL = BROKER_URL
    settings.SENTRY_DSN = SENTRY_DSN

    safe_settings = SafeExceptionReporterFilter().get_safe_settings()

    assert VALKEY_SECRET not in repr(safe_settings)
    assert SENTRY_KEY not in repr(safe_settings)


def test_the_smtp_login_is_hidden_and_the_rest_of_the_mailer_is_not(
    settings: Settings,
) -> None:
    # Postmark takes the server token as the username and the password.
    settings.MAILERS = {
        "default": {
            "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
            "OPTIONS": {
                "host": "smtp.postmarkapp.com",
                "username": "tests-only-smtp-token",
                "password": "tests-only-smtp-token",
            },
        },
    }

    safe_settings = SafeExceptionReporterFilter().get_safe_settings()

    assert "tests-only-smtp-token" not in repr(safe_settings["MAILERS"])
    assert safe_settings["MAILERS"]["default"]["OPTIONS"]["host"] == (
        "smtp.postmarkapp.com"
    )
    # Named like a login but not one: it stays readable in a report.
    assert safe_settings["AXES_USERNAME_FORM_FIELD"] == "username"
