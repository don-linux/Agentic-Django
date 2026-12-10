"""The 400 `fields` tree does not depend on Ninja's parameter names
(docs/DECISIONS.md#api-contract).

Ninja's error loc is (source, parameter name, field...) for a body and
(source, name) for a query, path, header, cookie, form or file parameter. Only
the first one or two parts are framework plumbing; a schema field may itself be
called body, path or query. Each item keeps Pydantic's own error type and
message (docs/api.md#error-body).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any
from uuid import UUID

from django.http import HttpRequest
from ninja import Cookie
from ninja import File
from ninja import Form
from ninja import Header
from ninja import Router
from ninja import UploadedFile
from ninja.errors import ValidationError
from ninja.testing import TestClient

from core.api.api import build_api
from core.api.schemas import InputSchema
from core.tests.ninja.support import make_api

if TYPE_CHECKING:
    from ninja.testing.client import NinjaResponse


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
    def named_payload(request: HttpRequest, payload: Payload) -> dict[str, bool]:
        return {"ok": True}

    @router.post("/named-body/", auth=None)
    def named_body(request: HttpRequest, body: Payload) -> dict[str, bool]:
        return {"ok": True}

    @router.get("/query-page/", auth=None)
    def query_page(
        request: HttpRequest, page: int, page_size: int = 1, other: int = 1
    ) -> dict[str, bool]:
        return {"ok": True}

    @router.get("/path/{item}/", auth=None)
    def path_item(request: HttpRequest, item: int) -> dict[str, bool]:
        return {"ok": True}

    @router.get("/header/", auth=None)
    def header_count(request: HttpRequest, x_count: Header[int]) -> dict[str, bool]:
        return {"ok": True}

    @router.get("/cookie/", auth=None)
    def cookie_count(request: HttpRequest, count: Cookie[int]) -> dict[str, bool]:
        return {"ok": True}

    @router.post("/form/", auth=None)
    def form_count(request: HttpRequest, count: Form[int]) -> dict[str, bool]:
        return {"ok": True}

    @router.post("/file/", auth=None)
    def file_upload(
        request: HttpRequest, upload: File[UploadedFile]
    ) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def _post(path: str, data: object) -> NinjaResponse:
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


def _fields(response: NinjaResponse) -> dict:
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    body = response.json()
    assert body["code"] == "validation_error"
    return body["fields"]


def _raised(errors: list[dict[str, Any]]) -> dict:
    """The `fields` of the 400 for a view that raises Ninja's ValidationError.

    Ninja raises it with Pydantic's error dicts (loc, type, msg); a view or a
    dependency may raise it too (https://django-ninja.dev/guides/errors/). This
    reaches shapes a single schema rarely produces, through the real handler.
    """
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.get("/raises/", auth=None)
    def raises(request: HttpRequest) -> dict[str, bool]:
        raise ValidationError(errors)

    api.add_router("/", router)
    return _fields(TestClient(api).get("/raises/"))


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


def test_a_parameter_error_is_keyed_by_the_parameter_whatever_its_source() -> None:
    # Ninja's loc starts with the source (path, header, cookie, form, file):
    # plumbing, as for query and body.
    client = _client()
    assert _fields(client.get("/path/x/")) == {"item": NOT_AN_INTEGER}
    assert _fields(client.get("/header/", headers={"X-Count": "x"})) == {
        "x_count": NOT_AN_INTEGER
    }
    assert _fields(client.get("/cookie/", COOKIES={"count": "x"})) == {
        "count": NOT_AN_INTEGER
    }
    assert _fields(client.post("/form/", data={"count": "x"})) == {
        "count": NOT_AN_INTEGER
    }
    assert _fields(client.post("/file/", data={})) == {"upload": MISSING}


def test_an_error_loc_without_a_parameter_source_is_kept_whole() -> None:
    fields = _raised(
        [
            {"loc": ("custom", "x"), "type": "missing", "msg": "m"},
            {"loc": (), "type": "missing", "msg": "m"},
        ]
    )
    missing = [{"code": "missing", "detail": "m"}]
    assert fields == {"custom": {"x": missing}, "non_field_errors": missing}


def test_an_unknown_field_is_unknown_field_whatever_its_value() -> None:
    # Pydantic's extra_forbidden is the registered code unknown_field
    # (docs/DECISIONS.md#api-contract), with Pydantic's message, at any depth and for
    # any value, None included.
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


def _error(field: str, typ: str, *nested: str) -> dict[str, object]:
    return {"loc": ("body", "body", field, *nested), "type": typ, "msg": typ}


def test_several_errors_on_one_field_all_survive_in_order() -> None:
    errors = [
        _error("title", "string_too_short"),
        _error("body", "missing"),
        _error("title", "string_pattern_mismatch"),
    ]

    assert _raised(errors) == {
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

    assert _raised(errors) == {
        "address": {
            "city": [{"code": "missing", "detail": "missing"}],
            "non_field_errors": [
                {"code": "first", "detail": "first"},
                {"code": "second", "detail": "second"},
            ],
        }
    }


def test_an_error_on_a_key_and_one_under_it_both_survive() -> None:
    # Pydantic reports a dict key it rejects at (field, key, "[key]") and the
    # value at (field, key), in that order: neither error may be lost, and
    # neither may turn the 400 into a 500. A key's own error before one under
    # it is test_a_leaf_and_a_nested_error_on_the_same_key_keep_both.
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
    assert _raised([under, on]) == {
        "quantities": {
            "x": {
                "[key]": [{"code": "uuid_parsing", "detail": "bad key"}],
                "non_field_errors": [{"code": "int_parsing", "detail": "bad value"}],
            }
        }
    }


class _Quantities(InputSchema):
    quantities: dict[UUID, int]


def test_a_bad_dict_key_and_value_is_a_400_through_ninja() -> None:
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.post("/q/", auth=None)
    def quantities(request: HttpRequest, body: _Quantities) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    response = TestClient(api).post(
        "/q/", json={"quantities": {"not-a-uuid": "x"}}, content_type="application/json"
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    tree = response.json()["fields"]["quantities"]["not-a-uuid"]
    assert set(tree) == {"[key]", "non_field_errors"}


def test_a_field_error_keeps_pydantic_s_type() -> None:
    error = {"type": "custom_rule", "msg": "Custom.", "loc": ("body", "body", "title")}
    assert _raised([error]) == {"title": [{"code": "custom_rule", "detail": "Custom."}]}


def test_a_leaf_and_a_nested_error_on_the_same_key_keep_both() -> None:
    # The key's own error goes under its non_field_errors; none is dropped.
    fields = _raised(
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
