"""A fake wall clock for tests whose limits are counted in minutes or hours.

allauth's rate limits, django-axes's cache counters and the local-memory test
cache read time.time(), and Django's sessions timezone.now(): the `clock` fixture
replaces both with a value the test moves forward. The root conftest.py loads it with
pytest_plugins.
"""

from __future__ import annotations

import time
from datetime import UTC
from datetime import datetime
from typing import TYPE_CHECKING
from unittest import mock

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator


class Clock:
    """The time the code under test reads, moved only by advance()."""

    def __init__(self) -> None:
        self.now = time.time()

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock() -> Iterator[Clock]:
    fake = Clock()
    with (
        mock.patch("time.time", side_effect=lambda: fake.now),
        mock.patch(
            "django.utils.timezone.now",
            side_effect=lambda: datetime.fromtimestamp(fake.now, UTC),
        ),
    ):
        yield fake
