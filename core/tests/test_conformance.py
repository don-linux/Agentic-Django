"""
The conformance test accepts 410 only where the contract can answer it, and
docs/api.md names each generation setting it changes.
"""

from __future__ import annotations

from pathlib import Path

from core.tests.conformance import ACCEPTED_STATUSES
from core.tests.conformance import GENERATION
from core.tests.conformance import acceptance_config
from core.tests.conformance import accepted_statuses
from core.tests.conformance import operation_checks

API_DOC = Path(__file__).resolve().parents[2] / "docs" / "api.md"
GONE: dict[str, dict[str, str]] = {"200": {}, "410": {}}


def test_a_deprecated_operation_that_declares_410_may_answer_it() -> None:
    operation = {"deprecated": True, "responses": GONE}
    assert accepted_statuses(operation) == [*ACCEPTED_STATUSES, "410"]
    # Ninja's schema dict has integer status keys until it is serialized.
    operation = {"deprecated": True, "responses": {200: {}, 410: {}}}
    assert accepted_statuses(operation) == [*ACCEPTED_STATUSES, "410"]


def test_410_needs_both_the_deprecation_and_the_declared_status() -> None:
    assert accepted_statuses({"responses": GONE}) == list(ACCEPTED_STATUSES)
    deprecated = {"deprecated": True, "responses": {"200": {}}}
    assert accepted_statuses(deprecated) == list(ACCEPTED_STATUSES)


def test_only_the_operations_with_more_statuses_get_a_block() -> None:
    schema = {
        "paths": {
            "/thing/": {
                "parameters": [],
                "get": {"operationId": "thing_get", "responses": {"200": {}}},
            },
            "/legacy/": {
                "get": {
                    "operationId": "legacy_get",
                    "deprecated": True,
                    "responses": GONE,
                }
            },
        }
    }

    assert operation_checks(schema) == [
        {
            "include-operation-id": "legacy_get",
            "checks": {
                "positive_data_acceptance": {
                    "expected-statuses": [*ACCEPTED_STATUSES, "410"]
                }
            },
        },
    ]


def test_every_other_operation_gets_the_default_statuses_only() -> None:
    config = acceptance_config({"paths": {}})

    assert config == {
        "checks": {
            "positive_data_acceptance": {"expected-statuses": list(ACCEPTED_STATUSES)}
        },
        "operations": [],
    }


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
