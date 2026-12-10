"""
The JSON error body is built without any API framework (core/errors.py).

The HTTP contract itself is tested in core/tests/http/test_error_format.py and
core/tests/http/test_error_views.py. See docs/api.md#error-body.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.test import RequestFactory

from core.errors import error_body
from core.errors import json_error
from core.errors import page_not_found
from core.exceptions import ApplicationError


def test_an_error_body_is_code_and_detail() -> None:
    assert error_body("not_found", "Not Found") == {
        "code": "not_found",
        "detail": "Not Found",
    }


def test_extra_is_added_only_when_given() -> None:
    assert error_body("x", "X.", extra={"available": 2}) == {
        "code": "x",
        "detail": "X.",
        "extra": {"available": 2},
    }
    # Given means not None: an empty extra is still part of the body.
    assert error_body("x", "X.", extra={}) == {"code": "x", "detail": "X.", "extra": {}}
    assert "extra" not in error_body("x", "X.")


def test_errors_built_outside_ninja_are_compact_utf8_json() -> None:
    # The same bytes as the API's renderer (docs/DECISIONS.md#api-contract): no spaces,
    # no \\u escapes.
    response = page_not_found(RequestFactory().get("/nowhere/"), Exception())
    assert response.content == b'{"code":"not_found","detail":"Not Found"}'
    assert json_error("not_found", "Où?", HTTPStatus.NOT_FOUND).content == (
        '{"code":"not_found","detail":"Où?"}'.encode()
    )


def test_application_error_rejects_codes_that_are_not_snake_case() -> None:
    code = "Bad Code"

    with pytest.raises(ValueError, match="snake_case"):
        ApplicationError("Message.", code=code)


def test_application_error_keeps_its_message_and_defaults_to_409() -> None:
    error = ApplicationError("Message.", code="some_rule")

    assert error.message == "Message."
    assert str(error) == "Message."
    assert error.status_code == HTTPStatus.CONFLICT
    assert error.extra is None


def test_a_business_rule_never_answers_400() -> None:
    # The request matched the schema: a 400 would refuse what the contract
    # allows (docs/DECISIONS.md#api-contract).
    with pytest.raises(ValueError, match="never answers 400"):
        ApplicationError("Message.", code="some_rule", status_code=400)
