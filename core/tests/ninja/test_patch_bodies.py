"""Every PATCH body is required, with one field or more (PatchSchema).

A PATCH that changes nothing is a client error: a missing body is Pydantic's
missing and {} is Pydantic's too_short, and the contract publishes
requestBody.required: true and minProperties: 1.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

import pytest
from django.http import HttpRequest  # noqa: TC002  # runtime: Ninja signature
from ninja import Router
from ninja.testing import TestClient
from pydantic import ValidationError

from core.api.api import api
from core.api.schemas import InputSchema
from core.api.schemas import PatchSchema
from core.tests.ninja.support import make_api

_REF_PREFIX = "#/components/schemas/"


class _Patch(PatchSchema):
    name: str | None = None
    note: str | None = None


class _NotAPatch(InputSchema):
    name: str | None = None


def _patch_body_problems(document: dict[str, Any]) -> list[str]:
    components = document.get("components", {}).get("schemas", {})
    problems: list[str] = []
    for path, item in document["paths"].items():
        operation = item.get("patch")
        if operation is None:
            continue
        body = operation.get("requestBody", {})
        schema = body.get("content", {}).get("application/json", {}).get("schema", {})
        component = components.get(schema.get("$ref", "").removeprefix(_REF_PREFIX))
        if body.get("required") is not True or component is None:
            problems.append(f"PATCH {path}: body not required")
        elif component.get("minProperties") != 1:
            problems.append(f"PATCH {path}: no minProperties: 1")
    return problems


def _probe():
    probe = make_api(throttle=[])
    router = Router()

    @router.patch("/patch/", auth=None)
    def patch(request: HttpRequest, body: _Patch) -> dict[str, Any]:
        return body.model_dump(exclude_unset=True)

    @router.patch("/not-a-patch/", auth=None)
    def not_a_patch(request: HttpRequest, body: _NotAPatch) -> dict[str, Any]:
        return body.model_dump(exclude_unset=True)

    probe.add_router("/", router)
    return probe


def test_every_published_patch_body_is_required_with_one_field() -> None:
    document = api.get_openapi_schema()

    assert any("patch" in item for item in document["paths"].values())
    assert _patch_body_problems(document) == []


def test_a_patch_body_that_is_not_a_patch_schema_is_reported() -> None:
    # path_prefix: the probe API is not mounted, so Ninja cannot reverse its root.
    problems = _patch_body_problems(_probe().get_openapi_schema(path_prefix=""))

    assert problems == ["PATCH /not-a-patch/: no minProperties: 1"]


def test_a_patch_schema_publishes_min_properties_and_stays_closed() -> None:
    schema = _Patch.model_json_schema()

    assert schema["minProperties"] == 1
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ("", "missing"),
        ("{}", "too_short"),
    ],
)
def test_a_patch_without_a_field_is_a_400(body: str, code: str) -> None:
    response = TestClient(_probe()).patch(
        "/patch/", body=body, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    errors = response.json()["fields"]["non_field_errors"]
    assert [error["code"] for error in errors] == [code]


def test_a_patch_returns_only_the_fields_it_sent() -> None:
    response = TestClient(_probe()).patch(
        "/patch/", json={"note": "x"}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"note": "x"}


def test_too_short_is_pydantic_s_own_error() -> None:
    with pytest.raises(ValidationError) as excinfo:
        _Patch.model_validate({})

    (error,) = excinfo.value.errors()
    assert error["type"] == "too_short"
    assert error["msg"] == (
        "Dictionary should have at least 1 item after validation, not 0"
    )
    assert error.get("ctx") == {
        "field_type": "Dictionary",
        "min_length": 1,
        "actual_length": 0,
    }


def test_a_body_that_is_not_an_object_gets_pydantic_s_model_error() -> None:
    # The same error as on a body without the check: it only looks at {}.
    with pytest.raises(ValidationError) as patch:
        _Patch.model_validate([])
    with pytest.raises(ValidationError) as plain:
        _NotAPatch.model_validate([])

    types = [error["type"] for error in patch.value.errors()]
    assert types == [error["type"] for error in plain.value.errors()]
    assert "too_short" not in types
