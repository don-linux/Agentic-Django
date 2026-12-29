"""What `check --deploy` refuses in production (core/checks.py)."""

from __future__ import annotations

import subprocess
from types import SimpleNamespace
from typing import TYPE_CHECKING

import pytest
from django.core.checks import run_checks

from core import checks
from core.tests.production_settings import (
    database_env,
    load_production_settings,
    run_python,
)

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

SETTINGS = (
    *("ALLOWED_HOSTS", "FRONTEND_URL", "DEFAULT_FROM_EMAIL", "MAILERS"),
    *("DATABASES", "VALKEY_URL", "CELERY_BROKER_URL", "STORAGES"),
)
DATABASE = "postgres://app:tests-only-password@{}"
VALKEY = "redis://:tests-only-password@{}"
S3 = {"DJANGO_STORAGE_BACKEND": "s3", "DJANGO_AWS_STORAGE_BUCKET_NAME": "bucket"}
VALKEY_TLS = "rediss://:tests-only-password@cache.tests.invalid:6380"


def _refused(monkeypatch: pytest.MonkeyPatch, **env: str) -> set[str]:
    """`id variable` of each error the checks find in production with `env`."""
    values = load_production_settings(*SETTINGS, env=env)
    monkeypatch.setattr(checks, "settings", SimpleNamespace(**values))
    errors = [
        *checks.check_public_names(),
        *checks.check_encrypted_connections(),
        *checks.check_valkey_password(),
    ]
    for error in errors:
        assert not any(len(value) > 1 and value in error.msg for value in env.values())
    return {f"{error.id} {error.msg.split()[0].rstrip(':')}" for error in errors}


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("DJANGO_ALLOWED_HOSTS", "*"),
        ("DJANGO_ALLOWED_HOSTS", "api.tests.invalid,*.tests.invalid"),
        ("DJANGO_ALLOWED_HOSTS", "api.example.com"),
        ("DJANGO_ALLOWED_HOSTS", "[::1]"),
        ("DJANGO_ALLOWED_HOSTS", "127.0.0.1"),
        ("DJANGO_DEFAULT_FROM_EMAIL", "Acme <noreply@Example.org>"),
        ("DJANGO_MAILER_HOST", "localhost"),
        ("FRONTEND_URL", "https://app.example.net"),
    ],
)
def test_a_name_nobody_can_reach_is_refused(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    assert _refused(monkeypatch, **{variable: value}) == {f"core.E001 {variable}"}


@pytest.mark.parametrize(
    ("variable", "value"),
    [
        ("DATABASE_URL", DATABASE.format("db.tests.invalid/app")),
        ("DATABASE_URL", DATABASE.format("db.tests.invalid/app?sslmode=require")),
        ("DATABASE_URL", DATABASE.format("/app?host=db.tests.invalid")),
        ("VALKEY_URL", f"{VALKEY_TLS}?ssl_cert_reqs=none"),
        ("VALKEY_URL", f"{VALKEY_TLS}?ssl_cert_reqs=optional"),
        ("VALKEY_URL", f"{VALKEY_TLS}?ssl_cert_reqs=required&ssl_cert_reqs=none"),
        ("VALKEY_URL", f"{VALKEY_TLS}?ssl_check_hostname=false"),
        ("CELERY_BROKER_URL", VALKEY.format("8.8.8.8:6379/1")),
        # Celery would not check the name in the server's certificate.
        ("CELERY_BROKER_URL", "amqps://app:tests-only-password@mq.tests.invalid//"),
        ("DJANGO_MAILER_USE_TLS", "false"),
        ("FRONTEND_URL", "http://app.tests.invalid"),
    ],
)
def test_an_unverified_connection_over_a_public_network_is_refused(
    monkeypatch: pytest.MonkeyPatch, variable: str, value: str
) -> None:
    refused = _refused(monkeypatch, **{variable: value})

    assert f"core.E002 {variable}" in refused
    # The broker is on the same server unless CELERY_BROKER_URL says otherwise.
    assert refused <= {f"core.E002 {variable}", "core.E002 CELERY_BROKER_URL"}


@pytest.mark.parametrize(
    "host",
    [
        "valkey",
        "10.0.0.7",
        "[fd00::7]",
        "host.docker.internal",
        "redis.railway.internal",
        "acme.flycast",
        "valkey.prod.svc",
        "valkey.prod.svc.cluster.local",
    ],
)
def test_a_private_network_needs_no_tls(
    monkeypatch: pytest.MonkeyPatch, host: str
) -> None:
    assert not _refused(
        monkeypatch,
        DATABASE_URL=DATABASE.format(f"{host}/app"),
        VALKEY_URL=VALKEY.format(f"{host}:6379"),
    )


def test_a_mail_relay_on_the_host_needs_no_tls(monkeypatch: pytest.MonkeyPatch) -> None:
    assert not _refused(
        monkeypatch,
        DJANGO_MAILER_HOST="host.docker.internal",
        DJANGO_MAILER_USE_TLS="false",
    )


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"DJANGO_ALLOWED_HOSTS": ".tests.invalid,notexample.com"},
        {"DATABASE_URL": DATABASE.format("db.tests.invalid/app?sslmode=verify-full")},
        {"VALKEY_URL": VALKEY_TLS},
        {"VALKEY_URL": f"{VALKEY_TLS}?ssl_cert_reqs=required"},
        {"DJANGO_MAILER_USE_SSL": "true"},
    ],
)
def test_real_names_and_verified_connections_pass(
    monkeypatch: pytest.MonkeyPatch, env: dict[str, str]
) -> None:
    assert not _refused(monkeypatch, **env)


# With the bucket in the path, as MinIO and others serve it, too.
@pytest.mark.parametrize("domain", ["media.example.com", "localhost:9000/media"])
def test_the_s3_endpoint_and_domain_are_checked_too(
    monkeypatch: pytest.MonkeyPatch, domain: str
) -> None:
    refused = _refused(
        monkeypatch,
        **S3,
        DJANGO_AWS_S3_ENDPOINT_URL="http://s3.tests.invalid",
        DJANGO_AWS_S3_CUSTOM_DOMAIN=domain,
    )

    assert refused == {
        "core.E001 DJANGO_AWS_S3_CUSTOM_DOMAIN",
        "core.E002 DJANGO_AWS_S3_ENDPOINT_URL",
    }


@pytest.mark.parametrize(
    "endpoint", ["https://s3.tests.invalid", "http://minio:9000", None]
)
def test_a_verified_or_private_s3_endpoint_passes(
    monkeypatch: pytest.MonkeyPatch, endpoint: str | None
) -> None:
    env = {} if endpoint is None else {"DJANGO_AWS_S3_ENDPOINT_URL": endpoint}

    assert not _refused(
        monkeypatch, **S3, **env, DJANGO_AWS_S3_CUSTOM_DOMAIN="media.tests.invalid"
    )


def test_a_valkey_without_a_password_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    refused = _refused(monkeypatch, VALKEY_URL="redis://valkey:6379")

    assert refused == {"core.E003 VALKEY_URL"}


def _check_deploy(**env: str) -> subprocess.CompletedProcess[str]:
    return run_python(
        "from django.core.management import execute_from_command_line\n"
        "from django.db import connection\n"
        # A check may do it, with the models of a project.
        "connection.ensure_connection()\n"
        "execute_from_command_line(['manage.py', 'check', '--deploy', "
        "'--fail-level', 'WARNING'])\n",
        env={
            "DJANGO_SETTINGS_MODULE": "config.settings.production",
            **database_env(),
            **env,
        },
    )


def test_a_production_environment_passes_check_deploy() -> None:
    # Warnings included: nothing for a deployment to learn to ignore.
    assert "no issues" in _check_deploy().stdout


def test_check_deploy_reports_every_problem_at_once() -> None:
    with pytest.raises(subprocess.CalledProcessError) as excinfo:
        _check_deploy(
            DJANGO_ALLOWED_HOSTS="*",
            FRONTEND_URL="http://app.tests.invalid",
            VALKEY_URL="redis://valkey:6379",
        )

    for check_id in ("core.E001", "core.E002", "core.E003"):
        assert check_id in excinfo.value.stderr


@pytest.mark.django_db
def test_only_a_deployment_runs_these_checks(settings: Settings) -> None:
    # Any of them would stop the development server, which runs the other checks.
    settings.ALLOWED_HOSTS = ["localhost"]

    def ids(*, deploy: bool) -> set[str | None]:
        return {error.id for error in run_checks(include_deployment_checks=deploy)}

    assert "core.E001" in ids(deploy=True)
    assert "core.E001" not in ids(deploy=False)
