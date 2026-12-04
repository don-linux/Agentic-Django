"""
The only framework-aware fixtures that framework-neutral tests use.

A test outside tests/ninja/ that needs a trusted proxy count asks for this
fixture and never patches Ninja itself. The root conftest.py loads it with
pytest_plugins.

Overrides Ninja 1.8.0's NINJA_NUM_PROXIES.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.test import override_settings

if TYPE_CHECKING:
    from conftest import TrustedProxies


@pytest.fixture
def trusted_proxies() -> TrustedProxies:
    """Return a function that overrides how many proxies the API trusts."""

    def count(value: int) -> override_settings:
        return override_settings(
            TRUSTED_PROXY_COUNT=value,
            NINJA_NUM_PROXIES=value,
        )

    return count
