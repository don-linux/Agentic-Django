"""docs/api.md names each generation setting the conformance test changes."""

from __future__ import annotations

from pathlib import Path

from core.tests.conformance import GENERATION

API_DOC = Path(__file__).resolve().parents[2] / "docs" / "api.md"


def _conformance_section(text: str) -> str:
    return text.split("## Contract conformance", 1)[1].split("\n## ", 1)[0]


def _unnamed_settings(section: str) -> list[str]:
    return [key for key in GENERATION if f"`generation.{key}`" not in section]


def test_docs_name_every_generation_setting() -> None:
    section = _conformance_section(API_DOC.read_text())

    assert _unnamed_settings(section) == []


def test_a_generation_setting_missing_from_the_docs_is_found() -> None:
    # The negative case: the same check on a section that names only allow-x00.
    section = "One generation setting stays: `generation.allow-x00` is off."

    assert _unnamed_settings(section) == ["with-security-parameters"]
