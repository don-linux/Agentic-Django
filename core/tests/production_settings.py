"""Read `config.settings.production` from tests without touching the active settings."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
import traceback
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING, Any

from django.conf import settings as active_settings

from config.settings.env import BaseEnv, LocalEnv, ProductionEnv

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

BASE_DIR = Path(__file__).resolve().parents[2]

# Throwaway values the production module requires. They must never be example values.
PRODUCTION_ENV = {
    "DJANGO_SECRET_KEY": "tests-only-production-secret-" + "k" * 40,
    "DJANGO_ADMIN_URL": "tests-admin/",
    "DJANGO_ALLOWED_HOSTS": "api.tests.invalid",
    "DJANGO_CSRF_TRUSTED_ORIGINS": "https://app.tests.invalid",
    "DJANGO_MAILER_HOST": "smtp.tests.invalid",
    "DJANGO_DEFAULT_FROM_EMAIL": "Tests <noreply@tests.invalid>",
    "FRONTEND_URL": "https://app.tests.invalid",
    "POSTGRES_DB": "tests",
    "POSTGRES_USER": "tests",
    "POSTGRES_PASSWORD": "tests-only-db-password",
    # On the private network, but not a host local settings take as their own.
    "VALKEY_URL": "redis://:tests-only-valkey-password@10.0.0.7:6379",
}

FAKE_DSN = "https://public@o0.ingest.sentry.invalid/1"

# Variables of the developer's shell or of the dev container (VALKEY_URL comes from
# compose) must never leak into the settings a subprocess test loads.
_CLEARED_PREFIXES = (
    "DJANGO_",
    "POSTGRES_",
    "ALLAUTH_",
    "SENTRY_",
    "VALKEY_",
    "CELERY_",
    "CORS_",
)

# And every variable a settings module reads, whatever its name (AXES_FAILURE_LIMIT,
# APP_RELEASE, FRONTEND_URL).
_SETTINGS_VARIABLES = frozenset().union(
    *(env_class.model_fields for env_class in (BaseEnv, LocalEnv, ProductionEnv))
)

_SETTINGS_PACKAGE = "config.settings"


class SettingsRefusedError(Exception):
    """A settings module refused to load; `stderr` is the traceback Python prints."""

    def __init__(self, error: BaseException) -> None:
        self.stderr = "".join(traceback.format_exception(error))
        super().__init__(self.stderr)


def load_production_settings(
    *names: str,
    env: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    return load_settings("config.settings.production", *names, env=env)


def load_settings(
    module: str,
    *names: str,
    env: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """
    Import a fresh copy of a settings module in this process and return `names`.

    The import sees a cleared environment plus PRODUCTION_ENV and `env`; a None
    value in `env` unsets that variable. Raises SettingsRefusedError when the
    module refuses the environment.
    See docs/development.md#production-settings-loader.
    """
    child_env = _child_env(env)
    if child_env.get("SENTRY_DSN"):
        msg = "A SENTRY_DSN initializes the Sentry SDK for the process: use run_python."
        raise ValueError(msg)
    with _environment(child_env), _fresh_settings_modules():
        try:
            settings = importlib.import_module(module)
        except Exception as error:
            raise SettingsRefusedError(error) from error
        values = {name: getattr(settings, name) for name in names}
    # The JSON round trip gives the values the shape the subprocess loader gave.
    return json.loads(json.dumps(values, default=str))


@contextmanager
def _environment(child_env: Mapping[str, str]) -> Generator[None]:
    saved = dict(os.environ)
    os.environ.clear()
    os.environ.update(child_env)
    try:
        yield
    finally:
        os.environ.clear()
        os.environ.update(saved)


@contextmanager
def _fresh_settings_modules() -> Generator[None]:
    # production.py mutates dicts it shares with base.py: a fresh base.py gives it
    # new dicts, so the settings this run uses are never touched.
    package = importlib.import_module(_SETTINGS_PACKAGE)
    saved = {
        name: module
        for name, module in sys.modules.items()
        if name.startswith(f"{_SETTINGS_PACKAGE}.")
    }
    saved_attributes = dict(vars(package))
    for name in saved:
        del sys.modules[name]
    try:
        yield
    finally:
        for name in [n for n in sys.modules if n.startswith(f"{_SETTINGS_PACKAGE}.")]:
            del sys.modules[name]
        sys.modules.update(saved)
        vars(package).clear()
        vars(package).update(saved_attributes)


def _child_env(env: Mapping[str, str | None] | None) -> dict[str, str]:
    child_env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(_CLEARED_PREFIXES) and key not in _SETTINGS_VARIABLES
    }
    child_env.update(PRODUCTION_ENV)
    # Local settings read the root .env unless this is empty: the developer's file
    # must never reach a test.
    child_env["DJANGO_ENV_FILE"] = ""
    # local.py refuses remote hosts unless this is set, and PRODUCTION_ENV names
    # reserved .invalid hosts. The tests of that guard unset it.
    child_env.setdefault("DJANGO_ALLOW_REMOTE_LOCAL", "true")
    for key, value in (env or {}).items():
        if value is None:
            child_env.pop(key, None)
        else:
            child_env[key] = value
    return child_env


_LOADER = (
    "import importlib, json, sys\n"
    "settings = importlib.import_module(sys.argv[1])\n"
    "values = {name: getattr(settings, name) for name in sys.argv[2:]}\n"
    "print(json.dumps(values, default=str))\n"
)


def database_env() -> dict[str, str]:
    """
    Return the database of this test run, for a process that runs the system checks.

    They may connect to it: a model with a GeneratedField makes Django ask its version.
    """
    database = active_settings.DATABASES["default"]
    return {
        "POSTGRES_DB": str(database["NAME"]),
        "POSTGRES_USER": str(database["USER"]),
        "POSTGRES_PASSWORD": str(database["PASSWORD"]),
        "POSTGRES_HOST": str(database["HOST"]),
        "POSTGRES_PORT": str(database["PORT"]),
    }


def load_settings_in_a_new_process(
    module: str,
    *names: str,
    env: Mapping[str, str | None] | None = None,
) -> dict[str, Any]:
    """load_settings in a fresh interpreter, for an environment that sets SENTRY_DSN."""
    return json.loads(run_python(_LOADER, module, *names, env=env).stdout)


def run_python(
    code: str,
    *args: str,
    env: Mapping[str, str | None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """
    Run `code` in a fresh interpreter with the environment load_settings uses.

    Only for what changes the whole process, such as initializing Sentry.
    """
    return subprocess.run(
        [sys.executable, "-c", code, *args],
        cwd=BASE_DIR,
        env=_child_env(env),
        capture_output=True,
        text=True,
        check=True,
    )
