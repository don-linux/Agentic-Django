"""
The environment variables each settings module reads, with their types.

One class per module: base.py reads BaseEnv, and local.py and production.py read
LocalEnv and ProductionEnv. A class lists what its own module reads, so a variable
two modules read with different rules appears in both (VALKEY_URL is required only
in production.py). A field is named exactly like its variable, and an empty
variable counts as unset. read_env() turns a missing or invalid value into
ImproperlyConfigured that names the variable and never prints its value.
See docs/settings.md#environment-variables.
"""

import os
from pathlib import Path
from typing import Annotated
from typing import Literal
from typing import override
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured
from pydantic import AfterValidator
from pydantic import BeforeValidator
from pydantic import SecretStr
from pydantic import ValidationError
from pydantic_settings import BaseSettings
from pydantic_settings import NoDecode
from pydantic_settings import PydanticBaseSettingsSource
from pydantic_settings import SecretsSettingsSource
from pydantic_settings import SettingsConfigDict

BASE_DIR = Path(__file__).resolve(strict=True).parent.parent.parent
PLACEHOLDER = "change-me"
# What Django's security.W009 asks of a SECRET_KEY.
SECRET_KEY_LENGTH = 50
SECRET_KEY_UNIQUE_CHARACTERS = 5


def split_commas(value: object) -> object:
    """Split a comma-separated value; items are stripped and empty ones dropped."""
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return value


def real_secret(value: SecretStr) -> SecretStr:
    """Refuse the change-me of docker/prod/.env.example."""
    if PLACEHOLDER in value.get_secret_value().lower():
        msg = "it still has the example value"
        raise ValueError(msg)
    return value


def strong_key(value: SecretStr) -> SecretStr:
    """Refuse the keys Django's security.W009 only warns about."""
    key = value.get_secret_value()
    if (
        len(key) < SECRET_KEY_LENGTH
        or len(set(key)) < SECRET_KEY_UNIQUE_CHARACTERS
        or key.startswith("django-insecure-")
    ):
        msg = f"it must be random, with {SECRET_KEY_LENGTH} characters or more"
        raise ValueError(msg)
    return value


def admin_path(value: str) -> str:
    """Return the admin's path as `name/`, refusing the ones every scanner tries."""
    path = f"{value.strip('/')}/"
    if PLACEHOLDER in path.lower() or path.lower() in {"/", "admin/"}:
        msg = "choose a path of your own"
        raise ValueError(msg)
    return path


def redis_url(value: SecretStr) -> SecretStr:
    """Refuse a scheme that would only fail at the first use, such as valkey://."""
    if urlsplit(value.get_secret_value()).scheme not in {"redis", "rediss"}:
        msg = "it must start with redis:// or rediss://"
        raise ValueError(msg)
    return value


# Comma-separated, not the JSON list pydantic-settings reads by default.
CommaList = Annotated[list[str], NoDecode, BeforeValidator(split_commas)]
RealSecret = Annotated[SecretStr, AfterValidator(real_secret)]
StrongKey = Annotated[RealSecret, AfterValidator(strong_key)]
StrongKeys = Annotated[list[StrongKey], NoDecode, BeforeValidator(split_commas)]


class EnvironmentVariables(BaseSettings):
    """Read the environment, then the secret files, by exact, case-sensitive name."""

    # A value that fails validation is never printed. No .env file: local.py
    # loads the root .env into the environment itself.
    model_config = SettingsConfigDict(
        case_sensitive=True, env_ignore_empty=True, hide_input_in_errors=True
    )

    @classmethod
    @override
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """The environment, then the files of the directory DJANGO_SECRETS_DIR names."""
        secrets = SecretsSettingsSource(
            settings_cls, secrets_dir=_secrets_dir(settings_cls)
        )
        return (init_settings, env_settings, secrets)


class BaseEnv(EnvironmentVariables):
    """The variables config/settings/base.py reads, in every environment."""

    APP_RELEASE: str = "dev"
    DJANGO_TIME_ZONE: str = "UTC"
    # It replaces the POSTGRES_* connection values.
    DATABASE_URL: SecretStr | None = None
    # Required without DATABASE_URL; base.py checks them.
    POSTGRES_DB: str | None = None
    POSTGRES_USER: str | None = None
    POSTGRES_PASSWORD: SecretStr | None = None
    POSTGRES_HOST: str = "postgres_db"
    POSTGRES_PORT: str = "5432"
    POSTGRES_CONNECT_TIMEOUT: int = 5
    # A secret: it carries the password.
    VALKEY_URL: Annotated[SecretStr, AfterValidator(redis_url)] = SecretStr(
        "redis://localhost:6379"
    )
    VALKEY_CACHE_DB: int = 0
    VALKEY_BROKER_DB: int = 1
    VALKEY_CONNECT_TIMEOUT: float = 1.0
    VALKEY_SOCKET_TIMEOUT: float = 1.0
    DJANGO_CACHE_KEY_PREFIX: str = "project"
    # Unset: VALKEY_URL, on VALKEY_BROKER_DB.
    CELERY_BROKER_URL: SecretStr | None = None
    CELERY_TASK_SOFT_TIME_LIMIT: int = 1500
    CELERY_TASK_TIME_LIMIT: int = 1800
    CELERY_WORKER_CONCURRENCY: int = 2
    CELERY_WORKER_MAX_TASKS_PER_CHILD: int = 100
    CELERY_WORKER_MAX_MEMORY_PER_CHILD: int = 200_000
    DJANGO_ARGON2_TIME_COST: int = 2
    DJANGO_ARGON2_MEMORY_COST_KIB: int = 102_400
    DJANGO_ARGON2_PARALLELISM: int = 8
    DJANGO_MEDIA_ROOT: str = str(BASE_DIR / "media/public")
    DJANGO_MEDIA_URL: str = "/media/"
    DJANGO_ADMINS: CommaList = []
    DJANGO_LOG_FORMAT: Literal["text", "json"] = "text"
    AXES_FAILURE_LIMIT: int = 5
    DJANGO_DEFAULT_FROM_EMAIL: str = "Project <noreply@example.com>"
    # Unset: the value of DJANGO_DEFAULT_FROM_EMAIL.
    DJANGO_SERVER_EMAIL: str | None = None
    DJANGO_EMAIL_SUBJECT_PREFIX: str = "[Project] "
    DJANGO_EMAIL_SIGNATURE_NAME: str = "Project"
    DJANGO_SIGNUP_OPEN: bool = True
    FRONTEND_URL: str = "http://localhost:3000"
    DJANGO_THROTTLE_ANON_RATE: str = "60/min"
    DJANGO_THROTTLE_USER_RATE: str = "600/min"
    CORS_ALLOWED_ORIGINS: CommaList = []


class LocalEnv(EnvironmentVariables):
    """The variables config/settings/local.py reads, with development defaults."""

    DJANGO_DEBUG: bool = True
    # Unset: local.py's insecure development key.
    DJANGO_SECRET_KEY: SecretStr | None = None
    DJANGO_MAILER_HOST: str = "mailpit"
    DJANGO_MAILER_PORT: int = 1025
    DJANGO_LOG_SQL: bool = False
    DJANGO_ALLOW_REMOTE_LOCAL: bool = False


class ProductionEnv(EnvironmentVariables):
    """The variables config/settings/production.py reads; no default: required."""

    DJANGO_LOG_FORMAT: Literal["text", "json"] = "json"
    FRONTEND_URL: str
    DJANGO_SECRET_KEY: StrongKey
    # Old keys still accepted for sessions and signed tokens while rotating.
    DJANGO_SECRET_KEY_FALLBACKS: StrongKeys = []
    # base.py reads the next four; here they may not hold the example value.
    DATABASE_URL: RealSecret | None = None
    POSTGRES_PASSWORD: RealSecret | None = None
    # Required: production must never fall back to base.py's localhost.
    VALKEY_URL: RealSecret
    CELERY_BROKER_URL: RealSecret | None = None
    DJANGO_ALLOWED_HOSTS: CommaList
    CONN_MAX_AGE: int = 60
    POSTGRES_STATEMENT_TIMEOUT_MS: int = 30_000
    POSTGRES_LOCK_TIMEOUT_MS: int = 0
    POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS: int = 60_000
    # True behind a pooler in transaction mode, such as PgBouncer.
    POSTGRES_DISABLE_SERVER_SIDE_CURSORS: bool = False
    # Proxies that append to X-Forwarded-For (nginx alone: 1).
    DJANGO_TRUSTED_PROXY_COUNT: int = 1
    DJANGO_SECURE_SSL_REDIRECT: bool = True
    DJANGO_CSRF_TRUSTED_ORIGINS: CommaList = []
    # Only for a frontend on another subdomain, which has to read the cookie.
    DJANGO_CSRF_COOKIE_DOMAIN: str | None = None
    DJANGO_SECURE_HSTS_SECONDS: int = 60
    DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS: bool = False
    DJANGO_SECURE_HSTS_PRELOAD: bool = False
    DJANGO_STORAGE_BACKEND: Literal["local", "s3"] = "local"
    # Required with DJANGO_STORAGE_BACKEND=s3; production.py checks it.
    DJANGO_AWS_STORAGE_BUCKET_NAME: str | None = None
    DJANGO_AWS_S3_REGION_NAME: str | None = None
    DJANGO_AWS_S3_ENDPOINT_URL: str | None = None
    DJANGO_AWS_S3_CUSTOM_DOMAIN: str | None = None
    DJANGO_MAILER_HOST: str
    # Unset: the standard port for the protocol, 587 with TLS and 465 with SSL.
    DJANGO_MAILER_PORT: int | None = None
    DJANGO_MAILER_USERNAME: str = ""
    DJANGO_MAILER_PASSWORD: SecretStr = SecretStr("")
    # STARTTLS, unless DJANGO_MAILER_USE_SSL asks for TLS from the first byte.
    DJANGO_MAILER_USE_TLS: bool = True
    DJANGO_MAILER_USE_SSL: bool = False
    DJANGO_MAILER_TIMEOUT: int = 10
    DJANGO_ADMIN_URL: Annotated[str, AfterValidator(admin_path)]
    # Empty: Sentry is off.
    SENTRY_DSN: SecretStr = SecretStr("")
    SENTRY_ENVIRONMENT: str = "production"
    SENTRY_TRACES_SAMPLE_RATE: float = 0.0


def _secrets_dir(env_class: type[BaseSettings]) -> Path | None:
    """
    The directory DJANGO_SECRETS_DIR names, such as /run/secrets, or None.

    A file there named like a variable, DJANGO_SECRET_KEY for example, holds its
    value. A name set both ways is refused: pydantic-settings would let the
    environment win, so a leftover variable would hide the secret silently.
    """
    raw = os.environ.get("DJANGO_SECRETS_DIR", "")
    if not raw:
        return None
    directory = Path(raw)
    if not directory.is_dir():
        msg = "DJANGO_SECRETS_DIR must name a directory."
        raise ImproperlyConfigured(msg)
    both = sorted(
        name
        for name in env_class.model_fields
        if os.environ.get(name) and (directory / name).exists()
    )
    if both:
        names = ", ".join(both)
        msg = (
            f"Set {names} either in the environment or in DJANGO_SECRETS_DIR, not both."
        )
        raise ImproperlyConfigured(msg)
    return directory


def read_env[E: EnvironmentVariables](env_class: type[E]) -> E:
    """
    Read `env_class` from the process environment and the secrets directory.

    Every missing or invalid variable is reported at once, by name. The values
    never appear in the message, which may reach a log or a terminal.
    """
    try:
        return env_class()
    except ValidationError as error:
        problems = [
            f"Set the {error_detail['loc'][0]} environment variable."
            if error_detail["type"] == "missing"
            else f"{error_detail['loc'][0]}: {error_detail['msg']}."
            for error_detail in error.errors()
        ]
        raise ImproperlyConfigured(" ".join(problems)) from None


def required[T](value: T | None, name: str) -> T:
    """Return `value`, refusing None: a variable only some settings require."""
    if value is None:
        msg = f"Set the {name} environment variable."
        raise ImproperlyConfigured(msg)
    return value
