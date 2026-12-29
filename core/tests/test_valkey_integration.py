"""
What only a real Valkey shows: what reaches it, TTLs, permissions.

Marker `valkey`: these need the dev-stack Valkey and fail, never skip, without it.
See docs/development.md#pytest.
"""

from __future__ import annotations

import uuid
from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from django.core.cache import caches
from django.core.cache.backends.redis import RedisCache
from django.test import Client
from redis.exceptions import NoPermissionError

from core.cache_backend import MAX_TTL
from core.cache_backend import ValkeyCache
from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD
from core.tests.valkey_fixtures import run_keys

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings
    from redis import Redis


pytestmark = [pytest.mark.valkey, pytest.mark.django_db]

ME_URL = "/api/v1/users/me/"
ONE_MINUTE = 60
# Seconds a slow run may take between a write and the TTL read.
TTL_SLACK = 5


def _close_to(ttl: int, seconds: int) -> bool:
    return seconds - TTL_SLACK <= ttl <= seconds


def test_every_call_reaches_the_server_with_its_arguments(
    valkey: ValkeyCache, valkey_client: Redis
) -> None:
    def ttl(key: str) -> int:
        return valkey_client.ttl(valkey.make_key(key, version=2))

    valkey.set("set", {"value": 42}, ONE_MINUTE, version=2)
    valkey.set_many({"many": 1}, ONE_MINUTE, version=2)
    assert valkey.add("add", 1, ONE_MINUTE, version=2) is True
    assert valkey.add("add", 5, ONE_MINUTE, version=2) is False
    assert [_close_to(ttl(key), ONE_MINUTE) for key in ("set", "many", "add")] == [
        True,
        True,
        True,
    ]

    assert valkey.incr("add", 3, version=2) == 1 + 3
    assert valkey.touch("add", 2 * ONE_MINUTE, version=2) is True
    assert _close_to(ttl("add"), 2 * ONE_MINUTE)

    assert valkey.get("set", version=2) == {"value": 42}
    assert valkey.get("set") is None
    assert valkey.get_many(["many", "none"], version=2) == {"many": 1}
    assert valkey.has_key("set", version=2) is True
    assert valkey.has_key("set") is False

    assert valkey.delete("set", version=2) is True
    valkey.delete_many(["many", "add"], version=2)
    assert valkey.get_many(["set", "many", "add"], version=2) == {}


def test_a_write_without_a_timeout_still_expires(
    valkey: ValkeyCache, valkey_client: Redis
) -> None:
    # Valkey evicts only keys that have a TTL, and the broker shares the server.
    valkey.set("kept", "value", None)

    assert _close_to(valkey_client.ttl(valkey.make_key("kept")), MAX_TTL)


@pytest.mark.usefixtures("valkey")
def test_every_key_the_application_writes_has_a_ttl(
    valkey_client: Redis,
    run_prefix: str,
    user_client: Client,
) -> None:
    owner = verified_user("ttl@example.com")
    # A throttled request, and a failed and a successful login (rate limits).
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK
    wrong = post_login(owner.email, "Wrong-H0rse-Battery")
    assert wrong.status_code == HTTPStatus.BAD_REQUEST
    assert post_login(owner.email, PASSWORD).status_code == HTTPStatus.OK

    ttls = {key: valkey_client.ttl(key) for key in run_keys(valkey_client, run_prefix)}

    for family in (
        "throttle_user",
        "allauth:rl:",
    ):
        assert any(family in key for key in ttls), f"no {family} key was written"
    # volatile-lru could evict none of them otherwise.
    assert [key for key, ttl in ttls.items() if ttl <= 0] == []


@pytest.mark.usefixtures("valkey")
def test_readiness_is_ok_with_valkey_up() -> None:
    response = Client().get("/health/")

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"ok\n"


@pytest.mark.usefixtures("valkey")
def test_readiness_is_503_when_the_valkey_user_cannot_write(
    valkey_client: Redis,
    settings: Settings,
    cache_config: dict[str, Any],
    run_prefix: str,
) -> None:
    # EXPIRE is a write command: a user that may only read connects, selects the
    # database and reads, but the probe is refused (NOPERM) and /health/ is 503.
    username, password = f"{run_prefix}-read-only", uuid.uuid4().hex
    admin = valkey_client
    admin.acl_setuser(
        username,
        enabled=True,
        passwords=[f"+{password}"],
        keys=["*"],
        categories=["+@read", "+@connection"],
        commands=["+select"],
    )
    try:
        options = {
            **cache_config["OPTIONS"],
            "username": username,
            "password": password,
        }
        settings.CACHES = {"default": {**cache_config, "OPTIONS": options}}
        backend = caches["default"]
        assert isinstance(backend, ValkeyCache)
        # Django's own has_key, without ValkeyCache's fail-open: an EXISTS as
        # that user, which raises if the user cannot connect, select or read.
        assert RedisCache.has_key(backend, "anything") is False

        with pytest.raises(NoPermissionError):
            backend.ping()
        response = Client().get("/health/")
    finally:
        admin.acl_deluser(username)

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.content == b"cache unavailable\n"
