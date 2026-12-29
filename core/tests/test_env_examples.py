"""The env examples are safe to copy: production refuses them until they are filled."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from config.settings.env import BaseEnv, LocalEnv, ProductionEnv
from core.tests.production_settings import (
    PRODUCTION_ENV,
    SettingsRefusedError,
    load_production_settings,
    load_settings,
)

BASE_DIR = Path(__file__).resolve().parents[2]
PROD_EXAMPLE = BASE_DIR / "docker" / "prod" / ".env.example"
# Set by the image and the Compose files, not by the operator.
SET_BY_COMPOSE = {
    *("DJANGO_MEDIA_ROOT", "DJANGO_SETTINGS_MODULE", "POSTGRES_HOST", "POSTGRES_PORT"),
}


def _assignments(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text().splitlines():
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key] = value.strip().strip("\"'")
    return values


def _refusal(**overrides: str) -> str:
    # Compose builds VALKEY_URL from the password when the example leaves it out.
    example = _assignments(PROD_EXAMPLE)
    env = {
        **example,
        "VALKEY_URL": f"redis://:{example['VALKEY_PASSWORD']}@valkey:6379",
        **overrides,
    }
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(env=env)
    return excinfo.value.stderr.strip().rsplit("\n", 1)[-1]


def test_a_verbatim_copy_of_the_production_example_is_refused() -> None:
    message = _refusal()

    for variable in ("DJANGO_SECRET_KEY", "DJANGO_ADMIN_URL", "POSTGRES_PASSWORD"):
        assert f"{variable}: " in message
    assert "VALKEY_URL: " in message


def test_real_secrets_alone_do_not_make_the_example_start() -> None:
    secrets = ("DJANGO_SECRET_KEY", "DJANGO_ADMIN_URL", "POSTGRES_PASSWORD")

    message = _refusal(
        VALKEY_URL=PRODUCTION_ENV["VALKEY_URL"],
        **{name: PRODUCTION_ENV[name] for name in secrets},
    )

    # The example leaves it empty: the settings still do not load.
    assert message.endswith("Set the DJANGO_MAILER_HOST environment variable.")


def test_a_filled_production_example_loads() -> None:
    env = {**_assignments(PROD_EXAMPLE), **PRODUCTION_ENV}

    values = load_production_settings("ALLOWED_HOSTS", env=env)

    assert values["ALLOWED_HOSTS"] == [PRODUCTION_ENV["DJANGO_ALLOWED_HOSTS"]]


def test_a_verbatim_copy_of_the_development_example_loads() -> None:
    env = {"DJANGO_ALLOW_REMOTE_LOCAL": None, **_assignments(BASE_DIR / ".env.example")}

    values = load_settings("config.settings.local", "DEBUG", env=env)

    assert values["DEBUG"] is True


def _keys(*examples: str) -> set[str]:
    # A key line, set or commented out: KEY=value or # KEY=value.
    pattern = re.compile(r"^(?:# )?([A-Z][A-Z0-9_]*)=", re.MULTILINE)
    return {
        key
        for name in examples
        for key in pattern.findall((BASE_DIR / name).read_text())
    }


def _shell_variables(*paths: Path) -> set[str]:
    # ${NAME}, not the $${NAME} that Compose leaves for the container's shell.
    pattern = re.compile(r"(?<!\$)\$\{([A-Z][A-Z0-9_]*)")
    return {name for path in paths for name in pattern.findall(path.read_text())}


def test_the_production_example_lists_every_variable() -> None:
    folder = BASE_DIR / "docker/prod"
    gunicorn = (folder / "gunicorn.conf.py").read_text()
    read = (
        {*BaseEnv.model_fields, *ProductionEnv.model_fields}
        | _shell_variables(folder / "compose.yaml", *folder.glob("*.sh"))
        | set(re.findall(r'_int_env\(\s*"([A-Z_]+)"', gunicorn))
    )

    assert read - SET_BY_COMPOSE - _keys("docker/prod/.env.example") == set()


def test_a_commented_number_of_the_production_example_is_the_default() -> None:
    shown = dict(
        re.findall(r"^# ([A-Z0-9_]+)=(\d+)$", PROD_EXAMPLE.read_text(), re.MULTILINE)
    )
    fields = {**BaseEnv.model_fields, **ProductionEnv.model_fields}
    defaults = {name: fields[name].default for name in shown if name in fields}

    assert defaults["CELERY_WORKER_CONCURRENCY"]
    assert {name: int(shown[name]) for name in defaults} == defaults


def test_the_development_examples_list_what_only_development_reads() -> None:
    read = {*LocalEnv.model_fields} | _shell_variables(
        BASE_DIR / "docker/dev/compose.yaml"
    )

    assert read - _keys(".env.example", "docker/dev/.env.example") == set()
