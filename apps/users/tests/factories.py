from __future__ import annotations

import secrets

from factory.declarations import LazyFunction
from factory.declarations import Sequence
from factory.django import DjangoModelFactory
from factory.django import Password
from factory.faker import Faker

from apps.users.models import User


class UserFactory(DjangoModelFactory[User]):
    # Unique in the run: two Faker addresses can be the same, and the unique
    # email would then fail a test at random.
    email = Sequence(lambda n: f"user-{n}@factory.example.com")
    name = Faker("name")
    # Hashed with make_password, a password passed to create() or build() too
    # (factory-boy's Transformer). Without one, a random password nobody knows.
    password = Password(LazyFunction(lambda: secrets.token_urlsafe(32)))

    class Meta:
        model = User
