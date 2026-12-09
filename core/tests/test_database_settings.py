from __future__ import annotations

from urllib.parse import quote

import pytest

from config.settings.base import build_postgres_options
from core.tests.production_settings import PRODUCTION_ENV
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings
from core.tests.production_settings import load_settings

# Production keeps connections for a minute; a URL's port is an int, not a string.
CONN_MAX_AGE_SECONDS = 60
CONNECT_TIMEOUT_SECONDS = 5
URL_PORT = 5433
VARS_PASSWORD = "vars-password-ok"
URL_PASSWORD = "url-pass"
# Characters a URL must percent-encode in its password.
RESERVED_CHARACTERS = "p@ss:w/#"


@pytest.mark.parametrize(
    ("statement_ms", "lock_ms", "idle_ms", "expected"),
    [
        (
            1,
            1,
            1,
            (
                "-c statement_timeout=1 -c lock_timeout=1"
                " -c idle_in_transaction_session_timeout=1"
            ),
        ),
    ],
)
def test_postgres_options_send_every_positive_timeout(
    statement_ms: int,
    lock_ms: int,
    idle_ms: int,
    expected: str,
) -> None:
    options = build_postgres_options(
        statement_timeout_ms=statement_ms,
        lock_timeout_ms=lock_ms,
        idle_in_transaction_timeout_ms=idle_ms,
    )

    assert options == expected


def test_production_bounds_connections_and_queries() -> None:
    database = load_production_settings("DATABASES")["DATABASES"]["default"]

    assert database["CONN_HEALTH_CHECKS"] is True
    assert database["CONN_MAX_AGE"] == CONN_MAX_AGE_SECONDS
    assert database["NAME"] == "tests"
    assert database["USER"] == "tests"
    assert database["PASSWORD"] == PRODUCTION_ENV["POSTGRES_PASSWORD"]
    assert database["OPTIONS"]["connect_timeout"] == CONNECT_TIMEOUT_SECONDS
    # A kept connection to a server that stops acknowledging gives up as soon.
    assert database["OPTIONS"]["tcp_user_timeout"] == CONNECT_TIMEOUT_SECONDS * 1000
    assert database["OPTIONS"]["options"] == (
        "-c statement_timeout=30000 -c idle_in_transaction_session_timeout=60000"
    )
    # Django's default: server-side cursors, for a direct connection.
    assert database["DISABLE_SERVER_SIDE_CURSORS"] is False


def test_production_can_turn_server_side_cursors_off_for_a_pooler() -> None:
    database = load_production_settings(
        "DATABASES", env={"POSTGRES_DISABLE_SERVER_SIDE_CURSORS": "true"}
    )["DATABASES"]["default"]

    assert database["DISABLE_SERVER_SIDE_CURSORS"] is True


def test_production_migrate_settings_drop_the_statement_timeout() -> None:
    database = load_production_settings(
        "DATABASES",
        env={
            "POSTGRES_STATEMENT_TIMEOUT_MS": "0",
            "POSTGRES_LOCK_TIMEOUT_MS": "10000",
            "POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS": "0",
        },
    )["DATABASES"]["default"]

    assert database["OPTIONS"]["options"] == "-c lock_timeout=10000"


def test_production_without_timeouts_sends_no_options() -> None:
    database = load_production_settings(
        "DATABASES",
        env={
            "POSTGRES_STATEMENT_TIMEOUT_MS": "0",
            "POSTGRES_IDLE_IN_TRANSACTION_TIMEOUT_MS": "0",
        },
    )["DATABASES"]["default"]

    assert "options" not in database["OPTIONS"]


def test_databases_come_from_postgres_vars_when_url_is_unset() -> None:
    database = load_settings(
        "config.settings.local",
        "DATABASES",
        env={
            "DATABASE_URL": None,
            "POSTGRES_DB": "from-vars",
            "POSTGRES_USER": "vars-user",
            "POSTGRES_PASSWORD": VARS_PASSWORD,
            "POSTGRES_HOST": "vars-host",
            "POSTGRES_PORT": "6543",
        },
    )["DATABASES"]["default"]

    assert database["ENGINE"] == "django.db.backends.postgresql"
    assert database["NAME"] == "from-vars"
    assert database["USER"] == "vars-user"
    assert database["PASSWORD"] == VARS_PASSWORD
    assert database["HOST"] == "vars-host"
    assert database["PORT"] == "6543"


def test_database_url_wins_over_postgres_vars() -> None:
    database = load_settings(
        "config.settings.local",
        "DATABASES",
        env={
            "DATABASE_URL": f"postgres://url-user:{URL_PASSWORD}@url-host:5433/url-db",
            "POSTGRES_DB": "from-vars",
            "POSTGRES_USER": "vars-user",
            "POSTGRES_PASSWORD": VARS_PASSWORD,
            "POSTGRES_HOST": "vars-host",
            "POSTGRES_PORT": "6543",
        },
    )["DATABASES"]["default"]

    assert database["NAME"] == "url-db"
    assert database["USER"] == "url-user"
    assert database["PASSWORD"] == URL_PASSWORD
    assert database["HOST"] == "url-host"
    assert database["PORT"] == URL_PORT


@pytest.mark.parametrize(
    "missing", ["POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD"]
)
def test_each_postgres_var_is_required_without_a_url(missing: str) -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_settings("config.settings.test", "DATABASES", env={missing: None})

    assert f"Set the {missing} environment variable." in excinfo.value.stderr


def test_an_empty_database_url_is_unset() -> None:
    database = load_settings(
        "config.settings.test", "DATABASES", env={"DATABASE_URL": ""}
    )["DATABASES"]["default"]

    assert database["NAME"] == PRODUCTION_ENV["POSTGRES_DB"]
    assert database["HOST"] == "postgres_db"


def test_a_database_url_password_is_percent_decoded() -> None:
    database = load_settings(
        "config.settings.test",
        "DATABASES",
        env={
            "DATABASE_URL": (
                f"postgres://url-user:{quote(RESERVED_CHARACTERS, safe='')}"
                "@url-host/url-db"
            )
        },
    )["DATABASES"]["default"]

    assert database["PASSWORD"] == RESERVED_CHARACTERS
    # No port in the URL: the driver's default, as with django-environ.
    assert database["PORT"] == ""
