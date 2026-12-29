"""What production reads from its environment, and what it refuses there."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from core.tests.production_settings import BASE_DIR
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings
from core.tests.production_settings import load_settings

STRONG_KEY = "tests-only-Kq8vN2xR7mPz4wLs9TjB6yHc3FdG5aUe1oIk0nMbVlXrQ"
# Production's HSTS max-age until the operator ramps it (docs/security.md#hsts).
DEFAULT_HSTS_SECONDS = 60


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("DJANGO_SECRET_KEY", "CHANGE-ME-" + STRONG_KEY),
        ("DJANGO_SECRET_KEY", "django-insecure-" + STRONG_KEY),
        ("DJANGO_SECRET_KEY", STRONG_KEY[:49]),
        ("DJANGO_SECRET_KEY", "abcd" * 20),
        ("DJANGO_SECRET_KEY_FALLBACKS", f"{STRONG_KEY},short-old-key"),
        ("DJANGO_ADMIN_URL", "change-me/"),
        ("DJANGO_ADMIN_URL", "/Admin"),
        ("DJANGO_ADMIN_URL", "//"),
        ("POSTGRES_PASSWORD", "change-me"),
        ("DATABASE_URL", "postgres://app:change-me@db:5432/app"),
        ("VALKEY_URL", "redis://:tests-only-change-me@valkey:6379"),
        ("VALKEY_URL", "valkey://:a-password@valkey:6379"),
        ("CELERY_BROKER_URL", "redis://:tests-only-change-me@valkey:6379/1"),
    ],
)
def test_an_example_or_weak_secret_is_refused_without_printing_it(
    variable: str, value: str
) -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(env={variable: value})

    message = excinfo.value.stderr.strip().rsplit("\n", 1)[-1]
    assert message.startswith("django.core.exceptions.ImproperlyConfigured: ")
    assert f"{variable}: " in message
    assert value not in excinfo.value.stderr


def test_the_shortest_strong_key_passes_and_old_keys_are_read() -> None:
    env = {
        "DJANGO_SECRET_KEY": STRONG_KEY[:50],
        "DJANGO_SECRET_KEY_FALLBACKS": STRONG_KEY,
    }

    values = load_production_settings("SECRET_KEY", "SECRET_KEY_FALLBACKS", env=env)

    assert values == {
        "SECRET_KEY": STRONG_KEY[:50],
        "SECRET_KEY_FALLBACKS": [STRONG_KEY],
    }


@pytest.mark.parametrize("value", ["staff-7f3k", "/staff-7f3k/"])
def test_the_admin_url_gets_the_slashes_a_route_needs(value: str) -> None:
    values = load_production_settings("ADMIN_URL", env={"DJANGO_ADMIN_URL": value})

    assert values["ADMIN_URL"] == "staff-7f3k/"


@pytest.mark.parametrize("module", ["config.settings.local", "config.settings.test"])
def test_development_keys_are_marked_insecure(module: str) -> None:
    # With DJANGO_SECRET_KEY unset, SECRET_KEY is the module's default.
    settings = load_settings(module, "SECRET_KEY", env={"DJANGO_SECRET_KEY": None})

    assert settings["SECRET_KEY"].startswith("django-insecure-")


def test_production_rejects_unset_allowed_hosts() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "ALLOWED_HOSTS",
            env={"DJANGO_ALLOWED_HOSTS": None},
        )
    # read_env names every required variable that is missing (config/settings/env.py).
    assert "Set the DJANGO_ALLOWED_HOSTS environment variable." in excinfo.value.stderr


def test_the_image_build_env_is_enough_for_collectstatic() -> None:
    # The image build gives collectstatic only the Dockerfile's own values. Run it
    # with exactly those, so a variable production starts to require fails here too,
    # not only in a clean `docker build`. Never PRODUCTION_ENV or this shell's env.
    collectstatic = "python manage.py collectstatic --noinput"
    dockerfile = (BASE_DIR / "docker/prod/Dockerfile").read_text()
    [run] = [
        line.removeprefix("RUN ")
        for line in dockerfile.replace("\\\n", " ").splitlines()
        if collectstatic in line
    ]
    assignments, _, _ = run.partition(collectstatic)
    assert "DJANGO_SETTINGS_MODULE=config.settings.production" in dockerfile
    env = {
        "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]]),
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
    }

    result = subprocess.run(
        ["/bin/sh", "-c", f"{assignments}{collectstatic} --dry-run --verbosity 0"],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_database_url_without_a_password_is_allowed() -> None:
    # Peer or trust auth: the URL carries no password at all.
    settings = load_production_settings(
        "DATABASES",
        env={
            "DATABASE_URL": "postgres://django@db:5432/project_db",
            "POSTGRES_PASSWORD": None,
        },
    )
    assert settings["DATABASES"]["default"]["PASSWORD"] == ""


def test_database_url_password_is_used_when_postgres_password_is_empty() -> None:
    settings = load_production_settings(
        "DATABASES",
        env={
            "DATABASE_URL": (
                "postgres://django:tests-only-db-password@db:5432/project_db"
            ),
            "POSTGRES_PASSWORD": "",
        },
    )
    assert settings["DATABASES"]["default"]["PASSWORD"] == "tests-only-db-password"


def test_production_https_and_cookie_defaults() -> None:
    settings = load_production_settings(
        "DEBUG",
        "SECURE_PROXY_SSL_HEADER",
        "SECURE_SSL_REDIRECT",
        "SESSION_COOKIE_SECURE",
        "SESSION_COOKIE_NAME",
        "CSRF_COOKIE_SECURE",
        "CSRF_COOKIE_NAME",
        "SECURE_HSTS_SECONDS",
        "SECURE_HSTS_INCLUDE_SUBDOMAINS",
        "SECURE_HSTS_PRELOAD",
        "SILENCED_SYSTEM_CHECKS",
        # Not a variable of production: a leftover line of a .env changes nothing.
        env={"DJANGO_DEBUG": "true"},
    )

    assert settings["DEBUG"] is False
    assert settings["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]
    assert settings["SECURE_SSL_REDIRECT"] is True
    assert settings["SESSION_COOKIE_SECURE"] is True
    assert settings["SESSION_COOKIE_NAME"] == "__Host-sessionid"
    assert settings["CSRF_COOKIE_SECURE"] is True
    assert settings["CSRF_COOKIE_NAME"] == "__Host-csrftoken"
    assert settings["SECURE_HSTS_SECONDS"] == DEFAULT_HSTS_SECONDS
    assert settings["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is False
    assert settings["SECURE_HSTS_PRELOAD"] is False
    assert settings["SILENCED_SYSTEM_CHECKS"] == ["security.W005", "security.W021"]


def test_a_frontend_on_another_subdomain_can_read_the_csrf_cookie() -> None:
    settings = load_production_settings(
        "CSRF_COOKIE_NAME",
        "CSRF_COOKIE_DOMAIN",
        "SESSION_COOKIE_NAME",
        env={"DJANGO_CSRF_COOKIE_DOMAIN": ".tests.invalid"},
    )

    assert settings == {
        "CSRF_COOKIE_NAME": "__Secure-csrftoken",
        "CSRF_COOKIE_DOMAIN": ".tests.invalid",
        # Never shared: it is the credential.
        "SESSION_COOKIE_NAME": "__Host-sessionid",
    }


def test_production_takes_its_secret_key_from_a_secret_file(tmp_path: Path) -> None:
    (tmp_path / "DJANGO_SECRET_KEY").write_text(STRONG_KEY + "\n")

    loaded = load_production_settings(
        "SECRET_KEY",
        env={"DJANGO_SECRET_KEY": None, "DJANGO_SECRETS_DIR": str(tmp_path)},
    )

    assert loaded["SECRET_KEY"] == STRONG_KEY


def test_ssl_alone_is_enough_to_choose_implicit_tls() -> None:
    # Django refuses use_tls and use_ssl together, and use_tls is on by default.
    mailers = load_production_settings(
        "MAILERS", env={"DJANGO_MAILER_USE_SSL": "true", "DJANGO_MAILER_PORT": "465"}
    )["MAILERS"]

    options = mailers["default"]["OPTIONS"]
    assert (options["use_ssl"], options["use_tls"]) == (True, False)
