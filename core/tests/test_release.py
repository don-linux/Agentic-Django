from __future__ import annotations

from core.tests.production_settings import load_settings


def test_release_comes_from_the_environment() -> None:
    values = load_settings(
        "config.settings.test",
        "APP_RELEASE",
        "LOG_FORMATTERS",
        env={"APP_RELEASE": "abc1234"},
    )

    assert values["APP_RELEASE"] == "abc1234"
    assert values["LOG_FORMATTERS"]["json"]["release"] == "abc1234"
