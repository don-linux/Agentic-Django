"""config/settings/base.py: the frontend pages allauth links to."""

from __future__ import annotations

import pytest

from config.settings.base import build_headless_frontend_urls


@pytest.mark.parametrize(
    "frontend_url",
    ["https://app.tests.invalid/", "https://app.tests.invalid"],
)
def test_headless_frontend_urls_drop_a_trailing_slash(frontend_url: str) -> None:
    assert build_headless_frontend_urls(frontend_url) == {
        "account_reset_password": "https://app.tests.invalid/account/password/reset",
        "account_signup": "https://app.tests.invalid/account/signup",
    }
