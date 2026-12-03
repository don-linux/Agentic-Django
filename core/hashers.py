"""Argon2 with its cost read from settings (DJANGO_ARGON2_* in the environment)."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.hashers import (
    Argon2PasswordHasher as DjangoArgon2PasswordHasher,
)


class Argon2PasswordHasher(DjangoArgon2PasswordHasher):
    """
    Django's Argon2 hasher with the cost from settings.

    time_cost, memory_cost and parallelism are the attributes Django documents
    for a subclass. They are read once, when Django first loads the hasher; a
    test that needs another cost lists a subclass in PASSWORD_HASHERS. See
    docs/deploy.md#capacity.
    """

    algorithm = "argon2"
    time_cost = settings.ARGON2_TIME_COST
    memory_cost = settings.ARGON2_MEMORY_COST_KIB
    parallelism = settings.ARGON2_PARALLELISM
