"""
Production refuses a database connection that would not verify the server, and
a plain one outside the private network.

See docs/deploy.md#managed-postgresql-or-valkey.
"""

from __future__ import annotations

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.guards import assert_production_database_tls
from config.settings.guards import is_on_a_private_network
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings

URL = "postgres://app:a-long-database-password@db.tests.invalid:5432/app"
REMOTE = "db.tests.invalid"


@pytest.mark.parametrize("sslmode", ["allow", "prefer", "require", "verify-ca"])
def test_tls_without_server_verification_is_refused(sslmode: str) -> None:
    with pytest.raises(ImproperlyConfigured, match="sslmode=verify-full"):
        assert_production_database_tls(host="postgres_db", sslmode=sslmode)


@pytest.mark.parametrize("sslmode", [None, "disable"])
def test_a_plain_connection_outside_the_private_network_is_refused(
    sslmode: str | None,
) -> None:
    with pytest.raises(ImproperlyConfigured, match="outside the private network"):
        assert_production_database_tls(host=REMOTE, sslmode=sslmode)


@pytest.mark.parametrize(
    ("host", "sslmode"),
    [
        ("postgres_db", None),
        ("postgres_db", "disable"),
        (REMOTE, "verify-full"),
    ],
)
def test_plain_on_the_private_network_or_verified_tls_is_accepted(
    host: str, sslmode: str | None
) -> None:
    assert_production_database_tls(host=host, sslmode=sslmode)


@pytest.mark.parametrize(
    "host",
    [
        "",  # a Unix socket
        "postgres_db",  # a Compose service
        "host.docker.internal",
        "127.0.0.1",
        "[::1]",
        "10.0.0.7",
        "192.168.1.20",
        "fd00::7",
        "169.254.0.5",
    ],
)
def test_private_network_hosts(host: str) -> None:
    assert is_on_a_private_network(host)


@pytest.mark.parametrize(
    "host",
    [
        "db.tests.invalid",
        "mydb.abc123.eu-west-1.rds.amazonaws.com",
        "8.8.8.8",
        "2606:4700:4700::1111",
        "[2606:4700:4700::1111]",
    ],
)
def test_hosts_that_may_be_across_the_internet(host: str) -> None:
    assert not is_on_a_private_network(host)


def test_production_reads_the_host_and_sslmode_of_database_url() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DATABASES", env={"DATABASE_URL": f"{URL}?sslmode=require"}
        )
    assert "sslmode=verify-full" in excinfo.value.stderr

    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings("DATABASES", env={"DATABASE_URL": URL})
    assert "outside the private network" in excinfo.value.stderr

    settings = load_production_settings(
        "DATABASES", env={"DATABASE_URL": f"{URL}?sslmode=verify-full"}
    )
    assert settings["DATABASES"]["default"]["OPTIONS"]["sslmode"] == "verify-full"
