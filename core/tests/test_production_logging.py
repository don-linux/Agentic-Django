from __future__ import annotations

from core.tests.production_settings import load_production_settings
from core.tests.production_settings import load_settings_in_a_new_process


def test_production_error_emails_use_the_fail_silent_mailer() -> None:
    settings = load_production_settings("LOGGING", "MAILERS")

    handler = settings["LOGGING"]["handlers"]["mail_admins"]
    assert handler["using"] == "admin-logging"
    assert handler["filters"] == ["require_debug_false", "skip_failed_probes"]
    admin_logging = settings["MAILERS"]["admin-logging"]
    default = settings["MAILERS"]["default"]
    assert admin_logging["BACKEND"] == default["BACKEND"]
    assert admin_logging["OPTIONS"] == {**default["OPTIONS"], "fail_silently": True}


def test_production_lines_are_json_with_the_request_id() -> None:
    console = load_production_settings("LOGGING")["LOGGING"]["handlers"]["console"]

    assert console["formatter"] == "json"
    assert console["filters"] == ["request_id"]


def _request_handlers(**env: str) -> list[str]:
    settings = load_production_settings("LOGGING", env=env)
    return settings["LOGGING"]["loggers"]["django.request"]["handlers"]


def test_no_error_emails_without_admins() -> None:
    assert _request_handlers() == ["console"]


def test_admins_from_env_get_error_emails() -> None:
    settings = load_production_settings(
        "ADMINS", env={"DJANGO_ADMINS": '"Ops" <ops@example.org>,dev@example.org'}
    )

    assert settings["ADMINS"] == ['"Ops" <ops@example.org>', "dev@example.org"]
    assert _request_handlers(DJANGO_ADMINS="ops@example.org") == [
        "console",
        "mail_admins",
    ]


def test_sentry_replaces_error_emails() -> None:
    # A SENTRY_DSN initializes Sentry for the whole process: load it in a new one.
    settings = load_settings_in_a_new_process(
        "config.settings.production",
        "LOGGING",
        env={
            "DJANGO_ADMINS": "ops@example.org",
            "SENTRY_DSN": "https://public@o0.ingest.sentry.invalid/1",
        },
    )
    handlers = settings["LOGGING"]["loggers"]["django.request"]["handlers"]

    assert handlers == ["console"]
