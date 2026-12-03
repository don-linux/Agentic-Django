"""core.hashers: Django's Argon2, its cost from settings (docs/deploy.md#capacity)."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.hashers import (
    Argon2PasswordHasher as DjangoArgon2PasswordHasher,
)
from django.contrib.auth.hashers import check_password
from django.test import override_settings
from django.utils.module_loading import import_string

from config.settings import base as base_settings
from core.hashers import Argon2PasswordHasher
from core.tests.credentials import PASSWORD


class CostlierArgon2PasswordHasher(Argon2PasswordHasher):
    # A cost raised after some passwords were hashed.
    memory_cost = Argon2PasswordHasher.memory_cost * 2


def _cost(hasher: type[DjangoArgon2PasswordHasher]) -> tuple[int, int, int]:
    return hasher.time_cost, hasher.memory_cost, hasher.parallelism


def _unloadable(paths: list[str]) -> list[str]:
    """The hashers among `paths` that cannot hash a password in this environment."""
    failing = []
    for path in paths:
        hasher = import_string(path)()
        try:
            hasher.encode(PASSWORD, hasher.salt())
        except ValueError:
            # Django's answer when the hasher's library is not installed.
            failing.append(path)
    return failing


def test_base_settings_list_the_configurable_argon2_and_pbkdf2() -> None:
    assert base_settings.PASSWORD_HASHERS == [
        "core.hashers.Argon2PasswordHasher",
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    ]


def test_every_listed_hasher_can_hash_a_password() -> None:
    assert _unloadable(base_settings.PASSWORD_HASHERS) == []


def test_a_hasher_without_its_library_is_reported() -> None:
    # bcrypt is not a dependency: Django lists the hasher but cannot load it.
    bcrypt = "django.contrib.auth.hashers.BCryptSHA256PasswordHasher"

    assert _unloadable([bcrypt]) == [bcrypt]


def test_the_argon2_cost_defaults_to_djangos() -> None:
    base = (
        base_settings.ARGON2_TIME_COST,
        base_settings.ARGON2_MEMORY_COST_KIB,
        base_settings.ARGON2_PARALLELISM,
    )

    assert base == _cost(DjangoArgon2PasswordHasher)


def test_the_hasher_hashes_with_the_cost_from_settings() -> None:
    from_settings = (
        settings.ARGON2_TIME_COST,
        settings.ARGON2_MEMORY_COST_KIB,
        settings.ARGON2_PARALLELISM,
    )
    hasher = Argon2PasswordHasher()

    params = hasher.decode(hasher.encode(PASSWORD, hasher.salt()))["params"]

    # The test settings set a cost of their own, so Django's would not pass.
    assert from_settings != _cost(DjangoArgon2PasswordHasher)
    assert _cost(Argon2PasswordHasher) == from_settings
    assert (params.time_cost, params.memory_cost, params.parallelism) == from_settings


@override_settings(
    PASSWORD_HASHERS=[f"{__name__}.CostlierArgon2PasswordHasher"],
)
def test_old_hashes_verify_and_are_rehashed_after_a_cost_change() -> None:
    hasher = Argon2PasswordHasher()
    encoded = hasher.encode(PASSWORD, hasher.salt())
    rehashed: list[str] = []

    assert check_password(PASSWORD, encoded, setter=rehashed.append)

    assert CostlierArgon2PasswordHasher().must_update(encoded)
    assert rehashed == [PASSWORD]
    assert not hasher.must_update(encoded)
