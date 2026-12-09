"""config/settings/env.py: how the settings read the environment."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import ImproperlyConfigured
from pydantic import ValidationError

from config.settings.env import BaseEnv
from config.settings.env import LocalEnv
from config.settings.env import ProductionEnv
from config.settings.env import read_env
from config.settings.env import required
from core.tests.production_settings import PRODUCTION_ENV
from core.tests.production_settings import load_settings

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic_settings import BaseSettings

# A value no message may print: it stands for a secret.
LEAK = "leak-c0ffee-SECRET"


def _validate(env_class: type[BaseSettings]) -> BaseSettings:
    # What read_env does before it rewrites the error: the required fields come
    # from the environment, not from arguments.
    return env_class()


@pytest.fixture
def production_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """The variables ProductionEnv requires, as the subprocess tests use them."""
    for name, value in PRODUCTION_ENV.items():
        monkeypatch.setenv(name, value)
    return monkeypatch


@pytest.mark.parametrize(
    ("raw", "items"),
    [
        # Items are stripped on both sides, and empty ones dropped: between two
        # commas, and a value of spaces alone.
        (" a ,b ", ["a", "b"]),
    ],
)
def test_a_list_is_comma_separated(
    monkeypatch: pytest.MonkeyPatch, raw: str, items: list[str]
) -> None:
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", raw)

    origins = read_env(BaseEnv).CORS_ALLOWED_ORIGINS

    assert origins == items


@pytest.mark.parametrize("raw", ["ok"])
def test_any_other_boolean_is_refused_by_name_without_its_value(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    # django-environ read every one of these as False, or "ok" as True, silently.
    monkeypatch.setenv("DJANGO_SIGNUP_OPEN", raw)

    with pytest.raises(ImproperlyConfigured) as excinfo:
        read_env(BaseEnv)

    message = str(excinfo.value)
    assert message.startswith("DJANGO_SIGNUP_OPEN: Input should be")
    assert LEAK not in message
    # Nothing chained: the pydantic error stays out of the traceback.
    assert excinfo.value.__cause__ is None
    assert excinfo.value.__suppress_context__ is True


def test_a_value_starting_with_a_dollar_sign_is_read_as_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A reader that expands "$NAME" to the variable NAME would lose a secret
    # that starts with "$".
    monkeypatch.setenv("HOME", "/home/somebody")
    monkeypatch.setenv("DJANGO_EMAIL_SIGNATURE_NAME", "$HOME")
    monkeypatch.setenv("VALKEY_PASSWORD", "$ecret-value")

    env = read_env(BaseEnv)

    assert env.DJANGO_EMAIL_SIGNATURE_NAME == "$HOME"
    assert env.VALKEY_PASSWORD.get_secret_value() == "$ecret-value"


def test_an_empty_optional_value_is_none(production_env: pytest.MonkeyPatch) -> None:
    production_env.setenv("DJANGO_AWS_S3_REGION_NAME", "")
    production_env.setenv("DJANGO_MAILER_PORT", "")
    production_env.setenv("DATABASE_URL", "")

    env = read_env(ProductionEnv)

    assert env.DJANGO_AWS_S3_REGION_NAME is None
    assert env.DJANGO_MAILER_PORT is None
    assert env.DATABASE_URL is None


def test_every_missing_required_variable_is_named_at_once(
    production_env: pytest.MonkeyPatch,
) -> None:
    missing = ("DJANGO_SECRET_KEY", "DJANGO_ADMIN_URL", "VALKEY_URL", "VALKEY_PASSWORD")
    for name in missing:
        production_env.delenv(name)

    with pytest.raises(ImproperlyConfigured) as excinfo:
        read_env(ProductionEnv)

    for name in missing:
        assert f"Set the {name} environment variable." in str(excinfo.value)


def test_an_invalid_value_is_named_without_its_value(
    production_env: pytest.MonkeyPatch,
) -> None:
    production_env.setenv("DJANGO_SECURE_HSTS_SECONDS", LEAK)
    production_env.setenv("DJANGO_SECRET_KEY_FALLBACKS", f"ok,{LEAK}")

    with pytest.raises(ImproperlyConfigured) as excinfo:
        read_env(ProductionEnv)

    message = str(excinfo.value)
    assert "DJANGO_SECURE_HSTS_SECONDS: Input should be a valid integer" in message
    assert LEAK not in message


def test_a_validation_error_never_shows_the_input(
    production_env: pytest.MonkeyPatch,
) -> None:
    # Called directly, without read_env: hide_input_in_errors keeps a value out
    # of the pydantic message too.
    production_env.setenv("DJANGO_SECURE_HSTS_SECONDS", LEAK)

    with pytest.raises(ValidationError) as excinfo:
        _validate(ProductionEnv)

    assert LEAK not in str(excinfo.value)


def test_required_refuses_only_none() -> None:
    assert required("", "POSTGRES_DB") == ""
    assert required("db", "POSTGRES_DB") == "db"
    with pytest.raises(
        ImproperlyConfigured, match=r"^Set the POSTGRES_DB environment variable\.$"
    ):
        required(None, "POSTGRES_DB")


def test_a_variable_two_modules_read_keeps_each_module_rule() -> None:
    assert BaseEnv.model_fields["DJANGO_DEBUG"].default is False
    assert LocalEnv.model_fields["DJANGO_DEBUG"].default is True
    assert BaseEnv.model_fields["DJANGO_LOG_FORMAT"].default == "text"
    assert ProductionEnv.model_fields["DJANGO_LOG_FORMAT"].default == "json"
    assert not BaseEnv.model_fields["VALKEY_URL"].is_required()
    assert ProductionEnv.model_fields["VALKEY_URL"].is_required()
    assert ProductionEnv.model_fields["VALKEY_PASSWORD"].is_required()


def test_a_secret_file_supplies_a_variable(
    production_env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Docker Compose mounts a secret at /run/secrets/<target>; the trailing
    # newline an editor adds is not part of the value.
    production_env.delenv("DJANGO_SECRET_KEY")
    (tmp_path / "DJANGO_SECRET_KEY").write_text("key-from-a-file\n")
    production_env.setenv("DJANGO_SECRETS_DIR", str(tmp_path))

    env = read_env(ProductionEnv)

    assert env.DJANGO_SECRET_KEY.get_secret_value() == "key-from-a-file"


def test_the_base_settings_read_the_secret_files_too(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("VALKEY_PASSWORD", raising=False)
    (tmp_path / "VALKEY_PASSWORD").write_text("valkey-from-a-file")
    monkeypatch.setenv("DJANGO_SECRETS_DIR", str(tmp_path))

    env = read_env(BaseEnv)

    assert env.VALKEY_PASSWORD.get_secret_value() == "valkey-from-a-file"


def test_a_variable_set_in_both_places_is_refused_by_name(
    production_env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # ProductionEnv declares VALKEY_PASSWORD first; the names come sorted.
    for name in ("VALKEY_PASSWORD", "DJANGO_MAILER_PASSWORD"):
        production_env.setenv(name, LEAK)
        (tmp_path / name).write_text(LEAK)
    production_env.delenv("DJANGO_ADMIN_URL")
    (tmp_path / "DJANGO_ADMIN_URL").write_text("only-in-a-file/")
    production_env.setenv("DJANGO_SECRETS_DIR", str(tmp_path))

    with pytest.raises(ImproperlyConfigured) as excinfo:
        read_env(ProductionEnv)

    assert str(excinfo.value) == (
        "Set DJANGO_MAILER_PASSWORD, VALKEY_PASSWORD either in the environment"
        " or in DJANGO_SECRETS_DIR, not both."
    )


def test_a_secrets_directory_that_does_not_exist_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # pydantic-settings would only warn, and every secret would be missing.
    monkeypatch.setenv("DJANGO_SECRETS_DIR", str(tmp_path / "missing"))

    with pytest.raises(
        ImproperlyConfigured, match=r"^DJANGO_SECRETS_DIR must name a directory\.$"
    ):
        read_env(BaseEnv)


def test_without_a_secrets_directory_no_file_is_read(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "VALKEY_PASSWORD").write_text("ignored")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("VALKEY_PASSWORD", raising=False)
    monkeypatch.setenv("DJANGO_SECRETS_DIR", "")

    env = read_env(BaseEnv)

    assert env.VALKEY_PASSWORD.get_secret_value() == ""


# A project's own values, as dev Compose passes the root .env to the containers.
PROJECT_VALUES = {
    "DJANGO_TIME_ZONE": "America/Mexico_City",
    "FRONTEND_URL": "https://app.acme.invalid",
    "CORS_ALLOWED_ORIGINS": "https://app.acme.invalid",
    "DJANGO_DEFAULT_FROM_EMAIL": "Acme <noreply@acme.invalid>",
    "DJANGO_SERVER_EMAIL": "errors@acme.invalid",
    "DJANGO_EMAIL_SUBJECT_PREFIX": "[Acme] ",
    "DJANGO_EMAIL_SIGNATURE_NAME": "Acme",
    "DJANGO_SIGNUP_OPEN": "false",
    "AXES_FAILURE_LIMIT": "9",
}
# What the tests assert, whatever the project sets (docs/settings.md#test).
TEMPLATE_DEFAULTS = {
    "TIME_ZONE": "UTC",
    "CELERY_TIMEZONE": "UTC",
    "FRONTEND_URL": "http://localhost:3000",
    "HEADLESS_FRONTEND_URLS": {
        "account_reset_password": "http://localhost:3000/account/password/reset",
        "account_signup": "http://localhost:3000/account/signup",
    },
    "CORS_ALLOWED_ORIGINS": [],
    "DEFAULT_FROM_EMAIL": "Project <noreply@example.com>",
    "SERVER_EMAIL": "Project <noreply@example.com>",
    "EMAIL_SUBJECT_PREFIX": "[Project] ",
    "ACCOUNT_EMAIL_SUBJECT_PREFIX": "[Project] ",
    "EMAIL_SIGNATURE_NAME": "Project",
    "MFA_TOTP_ISSUER": "Project",
    "PASSWORD_CONTEXT_WORDS": ["Project"],
    "SIGNUP_OPEN": True,
    "AXES_FAILURE_LIMIT": 5,
}


def test_the_test_settings_keep_the_template_defaults_the_tests_assert() -> None:
    values = load_settings(
        "config.settings.test", *TEMPLATE_DEFAULTS, env=PROJECT_VALUES
    )

    assert values == TEMPLATE_DEFAULTS
