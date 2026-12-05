"""core.hashers: Django's Argon2, its cost from settings (docs/deploy.md#capacity)."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.hashers import (
    Argon2PasswordHasher as DjangoArgon2PasswordHasher,
)
from django.contrib.auth.hashers import check_password
from django.test import override_settings

from config.settings import base as base_settings
from core.hashers import Argon2PasswordHasher
from core.tests.credentials import PASSWORD


def _cost(hasher: type[DjangoArgon2PasswordHasher]) -> tuple[int, int, int]:
    return hasher.time_cost, hasher.memory_cost, hasher.parallelism


def test_base_settings_list_the_configurable_argon2_and_pbkdf2() -> None:
    assert base_settings.PASSWORD_HASHERS == [
        "core.hashers.Argon2PasswordHasher",
        "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    ]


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


@override_settings(PASSWORD_HASHERS=base_settings.PASSWORD_HASHERS)
def test_a_hash_from_djangos_argon2_verifies_with_the_template_hasher() -> None:
    # Django picks the hasher by the algorithm a stored hash names: the
    # template's must keep claiming "argon2", or no existing hash verifies.
    django_hasher = DjangoArgon2PasswordHasher()
    encoded = django_hasher.encode(PASSWORD, django_hasher.salt())

    assert check_password(PASSWORD, encoded)
    assert not check_password(f"{PASSWORD}-wrong", encoded)
