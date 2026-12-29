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
SECRET_KEY = "tests-only-key-from-a-file-" + "k" * 40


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


def test_a_list_is_comma_separated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Items are stripped on both sides, and empty ones dropped: between two
    # commas, and a value of spaces alone.
    raw = " a ,, b , "
    items = ["a", "b"]

    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", raw)

    origins = read_env(BaseEnv).CORS_ALLOWED_ORIGINS

    assert origins == items


def test_an_empty_variable_is_unset(production_env: pytest.MonkeyPatch) -> None:
    production_env.setenv("DJANGO_AWS_S3_REGION_NAME", "")
    production_env.setenv("DJANGO_MAILER_PORT", "")
    production_env.setenv("DATABASE_URL", "")
    production_env.setenv("DJANGO_LOG_FORMAT", "")

    env = read_env(ProductionEnv)

    assert env.DJANGO_AWS_S3_REGION_NAME is None
    assert env.DJANGO_MAILER_PORT is None
    assert env.DATABASE_URL is None
    assert env.DJANGO_LOG_FORMAT == "json"


def test_every_missing_required_variable_is_named_at_once(
    production_env: pytest.MonkeyPatch,
) -> None:
    missing = (
        "DJANGO_SECRET_KEY",
        "DJANGO_ADMIN_URL",
        "VALKEY_URL",
        "FRONTEND_URL",
    )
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
    # Nothing chained: the pydantic error stays out of the traceback.
    assert excinfo.value.__cause__ is None
    assert excinfo.value.__suppress_context__ is True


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


def test_a_secret_file_supplies_a_variable(
    production_env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # Docker Compose mounts a secret at /run/secrets/<target>; the trailing
    # newline an editor adds is not part of the value.
    production_env.delenv("DJANGO_SECRET_KEY")
    (tmp_path / "DJANGO_SECRET_KEY").write_text(f"{SECRET_KEY}\n")
    production_env.setenv("DJANGO_SECRETS_DIR", str(tmp_path))

    env = read_env(ProductionEnv)

    assert env.DJANGO_SECRET_KEY.get_secret_value() == SECRET_KEY


def test_a_variable_set_in_both_places_is_refused_by_name(
    production_env: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    # ProductionEnv declares VALKEY_URL first; the names come sorted.
    for name in ("VALKEY_URL", "DJANGO_MAILER_PASSWORD"):
        production_env.setenv(name, LEAK)
        (tmp_path / name).write_text(LEAK)
    production_env.delenv("DJANGO_ADMIN_URL")
    (tmp_path / "DJANGO_ADMIN_URL").write_text("only-in-a-file/")
    production_env.setenv("DJANGO_SECRETS_DIR", str(tmp_path))

    with pytest.raises(ImproperlyConfigured) as excinfo:
        read_env(ProductionEnv)

    assert str(excinfo.value) == (
        "Set DJANGO_MAILER_PASSWORD, VALKEY_URL either in the environment"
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
    (tmp_path / "CELERY_BROKER_URL").write_text("ignored")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("CELERY_BROKER_URL", raising=False)
    monkeypatch.setenv("DJANGO_SECRETS_DIR", "")

    env = read_env(BaseEnv)

    assert env.CELERY_BROKER_URL is None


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
    "ACCOUNT_SIGNUP_ENABLED": True,
    "AXES_FAILURE_LIMIT": 5,
}


def test_the_test_settings_keep_the_template_defaults_the_tests_assert() -> None:
    values = load_settings(
        "config.settings.test", *TEMPLATE_DEFAULTS, env=PROJECT_VALUES
    )

    assert values == TEMPLATE_DEFAULTS


# A value for each variable that refuses "other". A boolean flips and a number adds one
# by itself.
OTHER_VALUES = {
    "DATABASE_URL": "postgres://other:tests-only-other@db.tests.invalid:5432/other",
    "DJANGO_MAILER_PORT": "2525",
    "DJANGO_SECRET_KEY": "other-tests-only-secret-" + "k" * 40,
    "DJANGO_SECRET_KEY_FALLBACKS": "old-tests-only-secret-" + "k" * 40,
    "DJANGO_STORAGE_BACKEND": "local",
    "VALKEY_URL": "redis://:tests-only-other@other.tests.invalid:6379",
}
# The options of S3 count only with S3.
S3 = {"DJANGO_STORAGE_BACKEND": "s3", "DJANGO_AWS_STORAGE_BUCKET_NAME": "bucket"}
# These change no setting: they start the SDK (core/tests/test_sentry.py) or lift a
# refusal (core/tests/test_local_settings.py).
NOT_SETTINGS = {
    "SENTRY_DSN",
    "SENTRY_ENVIRONMENT",
    "SENTRY_TRACES_SAMPLE_RATE",
    "DJANGO_ALLOW_REMOTE_LOCAL",
}
ENV_CLASSES: dict[str, type[BaseSettings]] = {
    "config.settings.base": BaseEnv,
    "config.settings.local": LocalEnv,
    "config.settings.production": ProductionEnv,
}


def _other_value(env_class: type[BaseSettings], name: str) -> str:
    if name in OTHER_VALUES:
        return OTHER_VALUES[name]
    default = env_class.model_fields[name].default
    if name == "DJANGO_LOG_FORMAT":
        return "json" if default == "text" else "text"
    if isinstance(default, bool):
        return str(not default).lower()
    if isinstance(default, int | float):
        return str(default + 1)
    return "other"


def _settings(module: str, env: dict[str, str]) -> dict[str, object]:
    values = load_settings(module, "__dict__", env=env)["__dict__"]
    return {name: value for name, value in values.items() if name.isupper()}


@pytest.mark.parametrize(
    ("module", "name"),
    [
        (module, name)
        for module, env_class in ENV_CLASSES.items()
        for name in env_class.model_fields
        if name not in NOT_SETTINGS
    ],
)
def test_every_variable_changes_a_setting(module: str, name: str) -> None:
    baseline = S3 if name.startswith(("DJANGO_AWS_", "DJANGO_STORAGE_")) else {}
    other = {name: _other_value(ENV_CLASSES[module], name)}

    # "other" is refused? Give the variable a value of its own in OTHER_VALUES.
    assert _settings(module, {**baseline, **other}) != _settings(module, baseline)


def test_a_password_may_not_hold_the_name_of_the_service() -> None:
    # config/settings/test.py pins the words: this is what the project gets.
    values = load_settings(
        "config.settings.base",
        "PASSWORD_CONTEXT_WORDS",
        env={"DJANGO_EMAIL_SIGNATURE_NAME": "Acme"},
    )

    assert values["PASSWORD_CONTEXT_WORDS"] == ["Acme"]
