from __future__ import annotations

import importlib.util
from typing import TYPE_CHECKING

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import ADMINS, APP_RELEASE, DATABASES, LOGGING, STORAGES
from .env import ProductionEnv, read_env, required

if TYPE_CHECKING:
    from .shapes import Mailer

_env = read_env(ProductionEnv)

DEBUG = False
SECRET_KEY = _env.DJANGO_SECRET_KEY.get_secret_value()
# Old keys still accepted for sessions and signed tokens while rotating.
SECRET_KEY_FALLBACKS = [
    key.get_secret_value() for key in _env.DJANGO_SECRET_KEY_FALLBACKS
]
ALLOWED_HOSTS = _env.DJANGO_ALLOWED_HOSTS

DATABASES["default"]["CONN_MAX_AGE"] = _env.CONN_MAX_AGE
# Persistent connections go stale when Postgres restarts; check before reusing one.
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
# A pooler in transaction mode may give the next transaction another server
# connection, where a server-side cursor of .iterator() does not exist.
# See docs/deploy.md#pgbouncer.
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = (
    _env.POSTGRES_DISABLE_SERVER_SIDE_CURSORS
)
# A runaway query, a stuck lock or a transaction left open must not hold a
# gunicorn thread or a server connection forever. start.sh migrates with no
# statement timeout and a lock timeout instead.
_server_timeouts = {
    "statement_timeout": _env.POSTGRES_STATEMENT_TIMEOUT_MS,
    "lock_timeout": _env.POSTGRES_LOCK_TIMEOUT_MS,
    "idle_in_transaction_session_timeout": _env.POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS,
}
# 0 sends nothing, for a pooler that refuses startup options. After those of
# DATABASE_URL (its currentSchema): libpq applies the last one.
_database_options = DATABASES["default"]["OPTIONS"]
_database_options["options"] = " ".join(
    [
        _database_options.get("options", ""),
        *(f"-c {name}={ms}" for name, ms in _server_timeouts.items() if ms),
    ]
).strip()

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Proxies that append to X-Forwarded-For: one count for core.net
# (django-axes), allauth's rate limits and Ninja. See
# docs/api.md#throttling.
TRUSTED_PROXY_COUNT = _env.DJANGO_TRUSTED_PROXY_COUNT
ALLAUTH_TRUSTED_PROXY_COUNT = TRUSTED_PROXY_COUNT
NINJA_NUM_PROXIES = TRUSTED_PROXY_COUNT
SECURE_SSL_REDIRECT = _env.DJANGO_SECURE_SSL_REDIRECT
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_NAME = "__Host-sessionid"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_NAME = "__Host-csrftoken"
if _env.DJANGO_CSRF_COOKIE_DOMAIN:
    # A __Host- cookie has no domain. See docs/clients.md#frontend-on-another-subdomain.
    CSRF_COOKIE_NAME = "__Secure-csrftoken"
    CSRF_COOKIE_DOMAIN = _env.DJANGO_CSRF_COOKIE_DOMAIN
CSRF_TRUSTED_ORIGINS = _env.DJANGO_CSRF_TRUSTED_ORIGINS
# Browsers cache it: keep 60 until HTTPS works everywhere. See docs/security.md#hsts.
SECURE_HSTS_SECONDS = _env.DJANGO_SECURE_HSTS_SECONDS
SECURE_HSTS_INCLUDE_SUBDOMAINS = _env.DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS
SECURE_HSTS_PRELOAD = _env.DJANGO_SECURE_HSTS_PRELOAD
# Django warns while the last two are off, which is how a deployment starts.
SILENCED_SYSTEM_CHECKS = ["security.W005", "security.W021"]

STORAGES["staticfiles"]["BACKEND"] = (
    "whitenoise.storage.CompressedManifestStaticFilesStorage"
)

# Optional object storage: DJANGO_STORAGE_BACKEND=s3 ("local" or "s3"), with an
# image built with the s3 extra. See docs/files.md#s3-compatible-storage-optional.
STORAGE_BACKEND = _env.DJANGO_STORAGE_BACKEND
if STORAGE_BACKEND == "s3":
    if importlib.util.find_spec("storages") is None:
        msg = (
            "DJANGO_STORAGE_BACKEND=s3 requires an image built with "
            "DOCKER_PROD_UV_EXTRAS=s3"
        )
        raise ImproperlyConfigured(msg)
    from botocore.config import Config

    # Give up before nginx does: boto3 alone waits 60 s for each reply, three times,
    # and a bucket that hangs would take every Gunicorn thread.
    AWS_S3_CLIENT_CONFIG = Config(
        signature_version="s3v4",
        connect_timeout=3,
        read_timeout=10,
        retries={"mode": "standard", "total_max_attempts": 2},
    )
    _bucket = {
        "bucket_name": required(
            _env.DJANGO_AWS_STORAGE_BUCKET_NAME, "DJANGO_AWS_STORAGE_BUCKET_NAME"
        ),
        "region_name": _env.DJANGO_AWS_S3_REGION_NAME,
        "endpoint_url": _env.DJANGO_AWS_S3_ENDPOINT_URL,
        # Never replace an object that has the same name; files stay immutable.
        "file_overwrite": False,
        # Access comes from the bucket policy (public/ readable), not object ACLs.
        "default_acl": None,
    }
    STORAGES["default"] = {
        "BACKEND": "core.s3.S3Storage",
        "OPTIONS": {
            **_bucket,
            "location": "public",
            "querystring_auth": False,
            "custom_domain": _env.DJANGO_AWS_S3_CUSTOM_DOMAIN,
        },
    }
    STORAGES["private"] = {
        "BACKEND": "core.s3.S3Storage",
        "OPTIONS": {**_bucket, "location": "private"},
    }

# From and subject prefix are shared with every environment
# (config/settings/base.py). DJANGO_MAILER_HOST is required: verification is
# mandatory, so without SMTP nobody can sign up.
MAILERS: dict[str, Mailer] = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": _env.DJANGO_MAILER_HOST,
            # Unset: the standard port for the protocol, 587 with TLS and 465 with SSL
            "port": _env.DJANGO_MAILER_PORT,
            "username": _env.DJANGO_MAILER_USERNAME,
            "password": _env.DJANGO_MAILER_PASSWORD.get_secret_value(),
            # Django refuses both at once.
            "use_tls": _env.DJANGO_MAILER_USE_TLS and not _env.DJANGO_MAILER_USE_SSL,
            "use_ssl": _env.DJANGO_MAILER_USE_SSL,
            # Seconds per SMTP operation; the request waits this long if the
            # provider hangs.
            "timeout": _env.DJANGO_MAILER_TIMEOUT,
        },
    },
}
# Error emails must never raise while Django is already handling a 500. With
# MAILERS defined, AdminEmailHandler leaves fail_silently to the mailer it uses.
MAILERS["admin-logging"] = {
    "BACKEND": MAILERS["default"]["BACKEND"],
    "OPTIONS": {**MAILERS["default"].get("OPTIONS", {}), "fail_silently": True},
}

ADMIN_URL = _env.DJANGO_ADMIN_URL


# Optional: an empty SENTRY_DSN disables Sentry (see SENTRY below). Read here
# because LOGGING depends on it.
SENTRY_DSN = _env.SENTRY_DSN.get_secret_value()

LOGGING["filters"]["require_debug_false"] = {"()": "django.utils.log.RequireDebugFalse"}
LOGGING["filters"]["skip_failed_probes"] = {"()": "core.logging.SkipFailedProbes"}
LOGGING["handlers"]["mail_admins"] = {
    "level": "ERROR",
    "filters": ["require_debug_false", "skip_failed_probes"],
    "class": "django.utils.log.AdminEmailHandler",
    "using": "admin-logging",
}
# JSON by default in production; DJANGO_LOG_FORMAT=text for plain lines.
LOGGING["handlers"]["console"]["formatter"] = _env.DJANGO_LOG_FORMAT
LOGGING["loggers"]["django.request"] = {
    # Error emails only when someone receives them and Sentry does not already
    # report the error (it would send every alert twice).
    "handlers": ["console", "mail_admins"]
    if ADMINS and not SENTRY_DSN
    else ["console"],
    "level": "ERROR",
    "propagate": False,
}

# No schema and no Swagger UI: both redirect to the admin's login, which would tell
# anyone DJANGO_ADMIN_URL. Clients read docs/openapi.json.
API_SCHEMA_URL = None

# Optional: an empty SENTRY_DSN (read above, before LOGGING) disables it.
# See docs/security.md#error-tracking.
if SENTRY_DSN:
    from core.sentry import init_sentry

    init_sentry(
        dsn=SENTRY_DSN,
        environment=_env.SENTRY_ENVIRONMENT,
        release=APP_RELEASE,
        traces_sample_rate=_env.SENTRY_TRACES_SAMPLE_RATE,
    )
