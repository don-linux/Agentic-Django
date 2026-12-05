"""The 400 `fields` tree does not depend on Ninja's parameter names (ADR 0005).

Ninja's error loc is (source, parameter name, field...) for a body and
(source, name) for query/path. Only the first one or two parts are framework
plumbing; a schema field may itself be called body, path or query. Each item
keeps Pydantic's own error type and message (docs/api.md#error-body).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from ninja import Router
from ninja.testing import TestClient

from core.api.api import build_api
from core.api.exceptions import _code_and_detail
from core.api.exceptions import _ninja_validation_fields
from core.api.schemas import InputSchema
from core.api.schemas import PublicId
from core.tests.ninja.support import make_api

if TYPE_CHECKING:
    from django.test import Client


class Address(InputSchema):
    city: str


class Payload(InputSchema):
    title: str
    body: str
    path: str
    page: int
    address: Address
    tags: list[int]


def _client() -> TestClient:
    api = build_api(
        urls_namespace=f"validation-shape-{id(object())}", auth=None, throttle=[]
    )
    router = Router()

    @router.post("/named-payload/", auth=None)
    def named_payload(request, payload: Payload):
        return {"ok": True}

    @router.post("/named-body/", auth=None)
    def named_body(request, body: Payload):
        return {"ok": True}

    @router.get("/query-page/", auth=None)
    def query_page(request, page: int, page_size: int = 1, other: int = 1):
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def _post(path: str, data: object):
    # ninja.testing builds an HttpRequest without a Content-Type
    # (ninja/testing/client.py), and the project parser answers 415 without one.
    return _client().post(path, json=data, content_type="application/json")


BAD = {"body": 1, "path": 2, "page": "x", "address": {}, "tags": [1, "y"]}
# Pydantic's error types and messages:
# https://docs.pydantic.dev/latest/errors/validation_errors/
MISSING = [{"code": "missing", "detail": "Field required"}]
NOT_A_STRING = [{"code": "string_type", "detail": "Input should be a valid string"}]
NOT_AN_INTEGER = [
    {
        "code": "int_parsing",
        "detail": (
            "Input should be a valid integer, unable to parse string as an integer"
        ),
    }
]


def _fields(response) -> dict:
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    body = response.json()
    assert body["code"] == "validation_error"
    return body["fields"]


def test_field_errors_are_keyed_by_field_whatever_the_parameter_name() -> None:
    expected = {
        "title": MISSING,
        "body": NOT_A_STRING,
        "path": NOT_A_STRING,
        "page": NOT_AN_INTEGER,
        "address": {"city": MISSING},
        "tags": {"1": NOT_AN_INTEGER},
    }
    assert _fields(_post("/named-payload/", BAD)) == expected
    assert _fields(_post("/named-body/", BAD)) == expected


@pytest.mark.parametrize(
    ("query", "field"), [("?page=x", "page"), ("?page=1&page_size=x", "page_size")]
)
def test_a_page_or_page_size_query_error_is_a_field_error_like_any_other(
    query: str, field: str
) -> None:
    response = _client().get(f"/query-page/{query}")
    assert _fields(response) == {field: NOT_AN_INTEGER}


def test_another_invalid_query_parameter_is_a_400_field_error() -> None:
    response = _client().get("/query-page/?page=1&other=x")
    assert _fields(response) == {"other": NOT_AN_INTEGER}


def test_an_error_loc_without_a_parameter_source_is_kept_whole() -> None:
    fields = _ninja_validation_fields(
        [
            {"loc": ("custom", "x"), "type": "missing", "msg": "m"},
            {"loc": (), "type": "missing", "msg": "m"},
        ]
    )
    missing = [{"code": "missing", "detail": "m"}]
    assert fields == {"custom": {"x": missing}, "non_field_errors": missing}


def test_an_unknown_field_is_unknown_field_whatever_its_value() -> None:
    # Pydantic's extra_forbidden is the registered code unknown_field (ADR 0005),
    # with Pydantic's message, at any depth and for any value, None included.
    valid = {"title": "t", "body": "b", "path": "p", "page": 1, "tags": []}
    response = _post(
        "/named-body/", {**valid, "address": {"city": "c", "zip": None}, "x": None}
    )
    unknown = [{"code": "unknown_field", "detail": "Extra inputs are not permitted"}]
    assert _fields(response) == {"address": {"zip": unknown}, "x": unknown}


def test_a_body_that_is_not_an_object_is_a_non_field_error() -> None:
    assert _fields(_post("/named-body/", [1, 2])) == {
        "non_field_errors": [
            {
                "code": "model_attributes_type",
                "detail": (
                    "Input should be a valid dictionary or object to extract "
                    "fields from"
                ),
            }
        ]
    }


@pytest.mark.django_db
def test_malformed_json_is_ninja_s_parse_error(user_client: Client) -> None:
    response = user_client.patch(
        "/api/v1/users/me/", data='{"name": ', content_type="application/json"
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "parse_error"
    # ninja/params/models.py: any parser failure is "Cannot parse request body".
    assert response.json()["detail"] == "Cannot parse request body"


def test_null_for_a_non_nullable_field_is_pydantic_s_string_type() -> None:
    fields = _fields(_post("/named-body/", {**BAD, "title": None}))
    assert fields["title"] == NOT_A_STRING


def _error(field: str, typ: str, *nested: str) -> dict[str, object]:
    return {"loc": ("body", "body", field, *nested), "type": typ, "msg": typ}


def test_several_errors_on_one_field_all_survive_in_order() -> None:
    errors = [
        _error("title", "string_too_short"),
        _error("body", "missing"),
        _error("title", "string_pattern_mismatch"),
    ]

    assert _ninja_validation_fields(errors) == {
        "title": [
            {"code": "string_too_short", "detail": "string_too_short"},
            {"code": "string_pattern_mismatch", "detail": "string_pattern_mismatch"},
        ],
        "body": [{"code": "missing", "detail": "missing"}],
    }


def test_errors_on_a_field_with_nested_errors_go_to_its_non_field_errors() -> None:
    errors = [
        _error("address", "missing", "city"),
        _error("address", "first"),
        _error("address", "second"),
    ]

    assert _ninja_validation_fields(errors) == {
        "address": {
            "city": [{"code": "missing", "detail": "missing"}],
            "non_field_errors": [
                {"code": "first", "detail": "first"},
                {"code": "second", "detail": "second"},
            ],
        }
    }


@pytest.mark.parametrize("key_first", [True, False])
def test_an_error_on_a_key_and_one_under_it_both_survive(*, key_first: bool) -> None:
    # Pydantic reports a dict key it rejects at (field, key, "[key]") and the
    # value at (field, key), in either order: neither error may be lost, and
    # neither may turn the 400 into a 500.
    under = {
        "loc": ("body", "body", "quantities", "x", "[key]"),
        "type": "uuid_parsing",
        "msg": "bad key",
    }
    on = {
        "loc": ("body", "body", "quantities", "x"),
        "type": "int_parsing",
        "msg": "bad value",
    }
    errors = [under, on] if key_first else [on, under]
    assert _ninja_validation_fields(errors) == {
        "quantities": {
            "x": {
                "[key]": [{"code": "uuid_parsing", "detail": "bad key"}],
                "non_field_errors": [{"code": "int_parsing", "detail": "bad value"}],
            }
        }
    }


class _Quantities(InputSchema):
    quantities: dict[PublicId, int]


def test_a_bad_dict_key_and_value_is_a_400_through_ninja() -> None:
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.post("/q/", auth=None)
    def quantities(request, body: _Quantities) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    response = TestClient(api).post(
        "/q/", json={"quantities": {"not-a-uuid": "x"}}, content_type="application/json"
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    tree = response.json()["fields"]["quantities"]["not-a-uuid"]
    assert set(tree) == {"[key]", "non_field_errors"}


@pytest.mark.parametrize(
    ("err", "expected"),
    [
        (
            {"type": "extra_forbidden", "msg": "Extra inputs are not permitted"},
            ("unknown_field", "Extra inputs are not permitted"),
        ),
        (
            {"type": "string_too_short", "msg": "String should have at least 3"},
            ("string_too_short", "String should have at least 3"),
        ),
        ({"type": "custom_rule", "msg": "Custom."}, ("custom_rule", "Custom.")),
    ],
)
def test_a_field_error_keeps_pydantic_s_type_except_unknown_field(
    err: dict[str, Any], expected: tuple[str, str]
) -> None:
    assert _code_and_detail(err) == expected


def test_a_leaf_and_a_nested_error_on_the_same_key_keep_both() -> None:
    # The key's own error goes under its non_field_errors; none is dropped.
    fields = _ninja_validation_fields(
        [
            {"loc": ("body", "body", "address"), "type": "missing", "msg": "m"},
            {"loc": ("body", "body", "address", "city"), "type": "missing", "msg": "m"},
        ]
    )
    assert fields == {
        "address": {
            "non_field_errors": [{"code": "missing", "detail": "m"}],
            "city": [{"code": "missing", "detail": "m"}],
        }
    }


def test_ninja_validation_fields_nests_and_keeps_the_pydantic_type() -> None:

    fields = _ninja_validation_fields(
        [
            {
                "loc": ("body", "body", "address", "street"),
                "type": "string_too_short",
                "msg": "too short",
            }
        ]
    )
    assert fields == {
        "address": {"street": [{"code": "string_too_short", "detail": "too short"}]}
    }
