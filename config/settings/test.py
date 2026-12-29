"""
Test settings: in-memory cache and broker; no worker, so no task runs.

See docs/settings.md#test.
"""

from typing import TYPE_CHECKING

from .base import *  # noqa: F403
from .base import INSTALLED_APPS
from .base import LOCAL_APPS
from .base import MIDDLEWARE
from .base import NINJA_DEFAULT_THROTTLE_RATES
from .base import STORAGES
from .base import build_headless_frontend_urls

if TYPE_CHECKING:
    from .shapes import Mailer

DEBUG = False

# Dev Compose injects the root .env into the containers, so the shell running the
# tests may hold any project value. The tests check the template's defaults; only
# the database and Valkey connection come from the environment.
# See docs/settings.md#test.
TIME_ZONE = "UTC"
CELERY_TIMEZONE = TIME_ZONE
FRONTEND_URL = "http://localhost:3000"
HEADLESS_FRONTEND_URLS = build_headless_frontend_urls(FRONTEND_URL)
CORS_ALLOWED_ORIGINS = []
DEFAULT_FROM_EMAIL = "Project <noreply@example.com>"
SERVER_EMAIL = DEFAULT_FROM_EMAIL
EMAIL_SUBJECT_PREFIX = "[Project] "
ACCOUNT_EMAIL_SUBJECT_PREFIX = EMAIL_SUBJECT_PREFIX
EMAIL_SIGNATURE_NAME = "Project"
MFA_TOTP_ISSUER = EMAIL_SIGNATURE_NAME
ACCOUNT_SIGNUP_ENABLED = True
# base.py derives it from the project's signature, before the pin above.
PASSWORD_CONTEXT_WORDS = (EMAIL_SIGNATURE_NAME,)
AXES_FAILURE_LIMIT = 5
SECRET_KEY = "django-insecure-" + "k" * 50
# WhiteNoise finds static files per request instead of scanning STATIC_ROOT at
# startup: tests run without collectstatic, and a missing staticfiles/ is a
# warning, which the suite turns into an error.
WHITENOISE_AUTOREFRESH = True

# Tests never reach a real Valkey, except the valkey suite.
# See docs/settings.md#test.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "KEY_PREFIX": "test",
    },
}
# A published task waits in this process and never runs. A test runs one with
# task.apply(), which raises its error. See docs/tasks.md#testing.
CELERY_BROKER_URL = "memory://"
CELERY_TASK_EAGER_PROPAGATES = True

# axes.W001: LocMemCache is per process. See docs/settings.md#test.
SILENCED_SYSTEM_CHECKS = ["axes.W001"]

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
# The smallest Argon2 cost, for core/tests/test_hashers.py: core.hashers reads it
# once, when the hasher's module is imported.
ARGON2_TIME_COST = 1
ARGON2_MEMORY_COST_KIB = 8
ARGON2_PARALLELISM = 1

MAILERS: dict[str, Mailer] = {
    "default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}
}

# Throttling stays on: global rates out of reach, scoped rates kept.
# See docs/api.md#throttling.
NINJA_DEFAULT_THROTTLE_RATES = {
    **NINJA_DEFAULT_THROTTLE_RATES,
    "anon": "10000/min",
    "user": "10000/min",
}

# Uploads go to memory: tests never touch the disk.
STORAGES["default"] = {"BACKEND": "django.core.files.storage.InMemoryStorage"}
STORAGES["private"] = {"BACKEND": "django.core.files.storage.InMemoryStorage"}

# Any test request that runs an N+1 query fails.
# See docs/development.md#n-plus-one.
INSTALLED_APPS = [*INSTALLED_APPS, "zeal"]
MIDDLEWARE = [*MIDDLEWARE, "zeal.middleware.zeal_middleware"]
ZEAL_RAISE = True
ZEAL_NPLUSONE_THRESHOLD = 3
ZEAL_SHOW_ALL_CALLERS = True
ZEAL_ALLOWLIST = [
    # allauth reads the same address several times in one request,
    {"model": "account.EmailAddress", "field": "get()"},
    # and, at a login, each session of the account and its user.
    {"model": "sessions.Session", "field": "get()"},
    {"model": "users.User", "field": "get()"},
]

# scripts/check.sh test lints the local apps' migrations for operations that lock or
# break a live database. See docs/deploy.md#migrate.
INSTALLED_APPS = [*INSTALLED_APPS, "django_migration_linter"]
MIGRATION_LINTER_OPTIONS = {
    "include_apps": [name.rpartition(".")[2] for name in LOCAL_APPS],
    # Migrations the linter is wrong about, by name: docs/ci.md#migration-lint.
    "ignore_name": [],
}
