"""config/settings/base.py: the frontend pages allauth links to."""

from __future__ import annotations

import pytest

from config.settings.base import build_headless_frontend_urls


@pytest.mark.parametrize(
    ("frontend_url", "base_url"),
    [
        ("https://app.tests.invalid/", "https://app.tests.invalid"),
        ("https://tests.invalid/BOX/", "https://tests.invalid/BOX"),
    ],
)
def test_headless_frontend_urls_drop_a_trailing_slash(
    frontend_url: str, base_url: str
) -> None:
    assert build_headless_frontend_urls(frontend_url) == {
        "account_reset_password": f"{base_url}/account/password/reset",
        "account_signup": f"{base_url}/account/signup",
    }
