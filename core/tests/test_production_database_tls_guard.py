"""
Production refuses a DATABASE_URL whose TLS would not verify the server.

See docs/deploy.md#managed-postgresql-or-valkey.
"""

from __future__ import annotations

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.guards import assert_production_database_tls
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings

URL = "postgres://app:a-long-database-password@db.internal:5432/app"


@pytest.mark.parametrize("sslmode", ["allow", "prefer", "require", "verify-ca"])
def test_tls_without_server_verification_is_refused(sslmode: str) -> None:
    with pytest.raises(ImproperlyConfigured, match="sslmode=verify-full"):
        assert_production_database_tls(sslmode=sslmode)


@pytest.mark.parametrize("sslmode", [None, "disable", "verify-full"])
def test_no_tls_or_verified_tls_is_accepted(sslmode: str | None) -> None:
    assert_production_database_tls(sslmode=sslmode)


def test_production_reads_the_sslmode_of_database_url() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DATABASES", env={"DATABASE_URL": f"{URL}?sslmode=require"}
        )
    assert "sslmode=verify-full" in excinfo.value.stderr

    settings = load_production_settings(
        "DATABASES", env={"DATABASE_URL": f"{URL}?sslmode=verify-full"}
    )
    assert settings["DATABASES"]["default"]["OPTIONS"]["sslmode"] == "verify-full"
