"""Local settings refuse a remote database or Valkey inherited from the shell."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_settings
from core.tests.production_settings import run_python

if TYPE_CHECKING:
    from pathlib import Path

# The dev stack, as docker/dev/compose.yaml and the root .env set it.
LOCAL = {
    # load_settings turns it on: PRODUCTION_ENV names remote hosts.
    "DJANGO_ALLOW_REMOTE_LOCAL": None,
    "POSTGRES_HOST": "postgres_db",
    "VALKEY_URL": "redis://valkey:6379",
}
SECRET = "a-production-password"


def test_manage_py_uses_the_local_settings_by_default() -> None:
    result = run_python(
        "import runpy, sys\n"
        "sys.argv = ['manage.py', 'diffsettings']\n"
        "runpy.run_path('manage.py', run_name='__main__')\n",
        env={**LOCAL, "DJANGO_SETTINGS_MODULE": None},
    )

    assert "SETTINGS_MODULE = 'config.settings.local'" in result.stdout


def _load(**env: str | None) -> dict[str, object]:
    return load_settings("config.settings.local", "DEBUG", env={**LOCAL, **env})


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"DATABASE_URL": "postgres://ci:ci@localhost:5432/app"},
        {"POSTGRES_HOST": "127.0.0.1", "VALKEY_URL": "redis://[::1]:6379"},
        # A Unix socket has no host.
        {"DATABASE_URL": "postgres://app@/app"},
        {"CELERY_BROKER_URL": "memory://"},
    ],
)
def test_the_dev_stack_and_loopback_are_accepted(env: dict[str, str]) -> None:
    assert _load(**env) == {"DEBUG": True}


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("DATABASE_URL", f"postgres://app:{SECRET}@prod.tests.invalid/app"),
        # A private address can be another machine's.
        ("POSTGRES_HOST", "10.0.0.5"),
        ("VALKEY_URL", f"redis://:{SECRET}@prod.tests.invalid:6379"),
        ("CELERY_BROKER_URL", f"redis://:{SECRET}@prod.tests.invalid:6379/1"),
    ],
)
def test_a_remote_server_is_refused_unless_it_is_allowed(
    variable: str, value: str
) -> None:
    with pytest.raises(SettingsRefusedError, match=variable) as excinfo:
        _load(**{variable: value})

    assert "DJANGO_ALLOW_REMOTE_LOCAL" in excinfo.value.stderr
    assert "prod.tests.invalid" not in excinfo.value.stderr
    assert SECRET not in excinfo.value.stderr
    assert _load(**{variable: value, "DJANGO_ALLOW_REMOTE_LOCAL": "true"})


def test_a_remote_database_from_the_env_file_is_refused(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=postgres://app@prod.tests.invalid/app\n")

    with pytest.raises(SettingsRefusedError, match="DATABASE_URL"):
        _load(DJANGO_ENV_FILE=str(env_file))
