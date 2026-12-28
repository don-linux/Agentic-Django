from __future__ import annotations

from typing import Any

import pytest

from config.settings.base import valkey_url
from core.tests.production_settings import load_settings
from core.tests.production_settings import run_python

VALKEY_BACKEND = "core.cache_backend.ValkeyCache"
SERVER = "redis://:tests-only-valkey-secret@cache:6379"
ONE_SECOND = 1.0
QUARTER_SECOND = 0.25
TWO_SECONDS = 2.0
HEALTH_CHECK_SECONDS = 30


def _default_cache() -> dict[str, Any]:
    """The cache base.py builds when the project sets no Valkey or cache value."""
    return load_settings("config.settings.base", "CACHES", env={"VALKEY_URL": SERVER})[
        "CACHES"
    ]["default"]


@pytest.mark.parametrize(
    ("base_url", "db", "expected"),
    [
        (
            "redis://u:tests-only-p%40ss@valkey:6379/7",
            1,
            "redis://u:tests-only-p%40ss@valkey:6379/1",
        ),
        (
            "rediss://cache.tests.invalid:6380?ssl_cert_reqs=required",
            0,
            "rediss://cache.tests.invalid:6380/0?ssl_cert_reqs=required",
        ),
    ],
)
def test_valkey_url_sets_the_database_and_keeps_scheme_and_query(
    base_url: str,
    db: int,
    expected: str,
) -> None:
    assert valkey_url(base_url, db) == expected


def test_the_cache_fails_fast() -> None:
    options = _default_cache()["OPTIONS"]

    assert options["socket_connect_timeout"] == ONE_SECOND
    assert options["socket_timeout"] == ONE_SECOND
    assert options["health_check_interval"] == HEALTH_CHECK_SECONDS


@pytest.mark.parametrize(
    "module",
    ["config.settings.base", "config.settings.local", "config.settings.production"],
)
def test_every_environment_but_tests_caches_in_valkey(module: str) -> None:
    caches = load_settings(
        module,
        "CACHES",
        env={"VALKEY_URL": SERVER},
    )["CACHES"]

    assert set(caches) == {"default"}
    assert caches["default"]["BACKEND"] == VALKEY_BACKEND
    assert caches["default"]["LOCATION"] == f"{SERVER}/0"


def test_timeouts_and_database_come_from_the_environment() -> None:
    default = load_settings(
        "config.settings.base",
        "CACHES",
        env={
            "VALKEY_CONNECT_TIMEOUT": "0.25",
            "VALKEY_SOCKET_TIMEOUT": "2",
            "VALKEY_CACHE_DB": "3",
        },
    )["CACHES"]["default"]

    assert default["OPTIONS"]["socket_connect_timeout"] == QUARTER_SECOND
    assert default["OPTIONS"]["socket_timeout"] == TWO_SECONDS
    assert default["LOCATION"].endswith("/3")


def test_local_settings_do_not_silence_the_axes_cache_check() -> None:
    result = run_python(
        "import config.settings.local as local\n"
        "print(getattr(local, 'SILENCED_SYSTEM_CHECKS', []))\n",
    )

    assert "axes.W001" not in result.stdout


def _key_prefix(value: str | None) -> str:
    caches = load_settings(
        "config.settings.base", "CACHES", env={"DJANGO_CACHE_KEY_PREFIX": value}
    )["CACHES"]
    return caches["default"]["KEY_PREFIX"]


def test_an_empty_cache_key_prefix_falls_back_to_the_default() -> None:
    # The default is the project slug, which the personalize skill rewrites.
    default = _key_prefix(None)

    assert default
    assert _key_prefix("") == default
    assert _key_prefix("acme") == "acme"
