# Imported first: it loads the root .env before base.py reads the environment.
from . import _env_file
from .base import *  # noqa: F403
from .base import CELERY_BROKER_URL
from .base import CORS_ALLOWED_ORIGINS
from .base import DATABASES
from .base import INSTALLED_APPS
from .base import LOGGING
from .base import MIDDLEWARE
from .base import VALKEY_URL
from .env import LocalEnv
from .env import read_env
from .guards import assert_local_targets

_env = read_env(LocalEnv)
# The env file this process loaded; empty when DJANGO_ENV_FILE turned the read off.
ENV_FILE = _env_file.ENV_FILE
DEBUG = _env.DJANGO_DEBUG
SECRET_KEY = (
    # Development/test only. Production requires DJANGO_SECRET_KEY.
    "django-insecure-zoqf21oQqQcQBGuQ15G-TyeQ7W8wnJq7Rd9pI99hBrk91xRuF7IVvsCN3D88F5jl"
    if _env.DJANGO_SECRET_KEY is None
    else _env.DJANGO_SECRET_KEY.get_secret_value()
)
# The frontend's dev server writes with the session cookie (docs/clients.md).
CSRF_TRUSTED_ORIGINS = CORS_ALLOWED_ORIGINS
# 10.0.2.2 is this machine for the Android emulator.
ALLOWED_HOSTS = ["localhost", "0.0.0.0", "127.0.0.1", "10.0.2.2"]  # noqa: S104

# Mailpit catches every message: http://localhost:8025
MAILERS = {
    "default": {
        "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "OPTIONS": {
            "host": _env.DJANGO_MAILER_HOST,
            "port": _env.DJANGO_MAILER_PORT,
            "timeout": 5,
        },
    },
}

# allauth's contract at /_allauth/openapi.json, to generate a client's types from
# (docs/clients.md#typed-clients). It needs PyYAML, a development package here. No
# HTML page: its script comes from a CDN, which the CSP refuses.
HEADLESS_SERVE_SPECIFICATION = True
HEADLESS_SPECIFICATION_TEMPLATE_NAME = None

INSTALLED_APPS = ["whitenoise.runserver_nostatic", *INSTALLED_APPS]

# Same check as the tests, but it logs a warning instead of failing the request.
INSTALLED_APPS += ["zeal"]
MIDDLEWARE = [*MIDDLEWARE, "zeal.middleware.zeal_middleware"]
ZEAL_RAISE = False
ZEAL_NPLUSONE_THRESHOLD = 3
ZEAL_SHOW_ALL_CALLERS = True
# allauth reads the same address several times in one request.
ZEAL_ALLOWLIST = [{"model": "account.EmailAddress", "field": "get()"}]

# DJANGO_LOG_SQL=True prints every query. See docs/development.md#sql-log.
if _env.DJANGO_LOG_SQL:
    LOGGING["loggers"] = {
        **LOGGING.get("loggers", {}),
        "django.db.backends": {
            "level": "DEBUG",
            "handlers": ["console"],
            "propagate": False,
        },
    }

assert_local_targets(
    {
        "DATABASE_URL or POSTGRES_HOST": DATABASES["default"].get("HOST") or "",
        "VALKEY_URL": VALKEY_URL,
        "CELERY_BROKER_URL": CELERY_BROKER_URL,
    },
    allow_remote=_env.DJANGO_ALLOW_REMOTE_LOCAL,
)
