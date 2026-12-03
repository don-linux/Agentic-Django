"""docs/openapi.json declares every status the runtime answers (docs/api.md).

Every operation lists 406/429, and 401/403 unless it is public; writes add
400/415, lookups add 404, paginated lists (a page or cursor parameter) add 400,
cursor lists also 404, and the WWW-Authenticate and Retry-After headers are
documented.
oasdiff does not flag a removed error response, so this test is the only guard.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from django.test import Client

from core.api.api import api
from core.tests.accounts import token_for

if TYPE_CHECKING:
    from apps.users.models import User

COMMON = {"401", "403", "406", "429"}
WRITE = {"400", "415"}
PAGE_PARAMETERS = {"page", "cursor"}


def _operations() -> dict[tuple[str, str], dict[str, Any]]:
    paths = api.get_openapi_schema()["paths"]
    return {(p, m.upper()): op for p, item in paths.items() for m, op in item.items()}


def _expected_codes(path: str, method: str, op: dict[str, Any]) -> set[str]:
    expected = set(COMMON)
    if not op.get("security"):
        # A public operation (auth=None) answers no 401 and no 403
        # (docs/api.md#permissions-and-public-endpoints).
        expected -= {"401", "403"}
    if method in {"POST", "PUT", "PATCH"}:
        expected |= WRITE
    query = _query(op)
    if "{" in path or "cursor" in query:
        # A cursor the server did not issue is a 404 (docs/api.md#pagination).
        expected.add("404")
    if query & PAGE_PARAMETERS:
        # A malformed page, page_size or cursor (docs/api.md#pagination).
        expected.add("400")
    return expected


def _query(op: dict[str, Any]) -> set[str]:
    return {p["name"] for p in op.get("parameters", []) if p["in"] == "query"}


def test_every_operation_declares_the_shared_error_responses() -> None:
    for (path, method), op in _operations().items():
        codes = {str(code) for code in op["responses"]}
        # The success status depends on the operation: 200, 201 (create), 202, 204.
        assert any(code.startswith("2") for code in codes), (path, method)
        expected = _expected_codes(path, method, op)
        assert expected <= codes, (path, method, sorted(expected - codes))


def test_a_page_number_list_declares_no_404() -> None:
    # A page past the last one is a 200 with no items.
    lists = [
        (path, op)
        for (path, _method), op in _operations().items()
        if "page" in _query(op) and "{" not in path
    ]

    assert lists
    for path, op in lists:
        assert "404" not in {str(code) for code in op["responses"]}, path


def test_only_a_public_operation_may_leave_out_401_and_403() -> None:
    public: dict[str, Any] = {"operationId": "things_retrieve", "responses": {}}
    private = {**public, "security": [{"XSessionTokenAuth": []}]}
    assert _expected_codes("/api/v1/things/", "GET", public) == {"406", "429"}
    assert {"401", "403"} <= _expected_codes("/api/v1/things/", "GET", private)


@pytest.mark.parametrize(
    ("parameter", "expected", "absent"),
    [("page", {"400"}, {"404"}), ("cursor", {"400", "404"}, set())],
)
def test_a_paginated_list_is_recognized_by_its_parameters(
    parameter: str, expected: set[str], absent: set[str]
) -> None:
    op: dict[str, Any] = {
        "operationId": "things_feed",
        "parameters": [{"name": parameter, "in": "query"}],
        "security": [{"XSessionTokenAuth": []}],
    }
    codes = _expected_codes("/api/v1/things/", "GET", op)

    assert expected <= codes
    assert not absent & codes


def test_error_responses_document_their_headers() -> None:
    for op in _operations().values():
        responses = {str(code): body for code, body in op["responses"].items()}
        assert "WWW-Authenticate" in responses["401"]["headers"]
        assert responses["429"]["headers"]["Retry-After"]["schema"] == {
            "type": "integer"
        }
        assert responses["406"]["description"] != "Not Acceptable"


def test_a_400_mentions_a_body_only_on_an_operation_with_one() -> None:
    # A list's 400 is a malformed query parameter: there is no body to parse.
    for (path, method), op in _operations().items():
        responses = {str(code): body for code, body in op["responses"].items()}
        if "400" not in responses:
            continue
        mentions_body = "body" in responses["400"]["description"]
        assert mentions_body == ("requestBody" in op), (path, method)


def test_read_only_and_non_nullable_fields_match_the_runtime() -> None:
    schemas = api.get_openapi_schema()["components"]["schemas"]
    user = schemas["UserOut"]["properties"]
    assert user["id"]["readOnly"] is True
    assert user["url"]["readOnly"] is True
    # null is a 400 string_type at runtime, so the request schema must not offer it.
    assert schemas["UserUpdateIn"]["properties"]["name"] == {
        "maxLength": 255,
        "title": "Name",
        "type": "string",
    }


@pytest.mark.django_db
def test_statuses_seen_at_runtime_are_declared(user: User) -> None:
    ops = _operations()
    other = "00000000-0000-4000-8000-000000000000"
    client = Client(headers={"X-Session-Token": token_for(user)})
    probes = [
        ("GET", "/api/v1/users/", {}, None),
        ("GET", "/api/v1/users/?page=99", {}, None),
        ("GET", "/api/v1/users/?page=1001", {}, None),
        ("GET", "/api/v1/users/?page=abc", {}, None),
        ("GET", "/api/v1/users/?page_size=0", {}, None),
        ("GET", "/api/v1/users/me/", {"HTTP_ACCEPT": "text/html"}, None),
        ("PATCH", "/api/v1/users/me/", {}, "name=x"),
        ("PATCH", "/api/v1/users/me/", {}, '{"name": null}'),
        ("GET", f"/api/v1/users/{other}/", {}, None),
        ("PATCH", f"/api/v1/users/{user.public_id}/", {}, '{"name": "x"}'),
    ]
    for method, url, extra, body in probes:
        kwargs: dict[str, Any] = dict(extra)
        if body is not None:
            ctype = "application/json" if body.startswith("{") else "text/plain"
            kwargs.update(data=body, content_type=ctype)
        response = client.generic(method, url, **kwargs)
        template = url.split("?")[0].replace(str(user.public_id), "{id}")
        template = template.replace(other, "{id}")
        op = ops[(template, method)]
        declared = {str(code) for code in op["responses"]}
        assert str(response.status_code) in declared, (
            method,
            url,
            response.status_code,
        )
    anonymous = Client().get("/api/v1/users/me/")
    assert anonymous.status_code == HTTPStatus.UNAUTHORIZED
