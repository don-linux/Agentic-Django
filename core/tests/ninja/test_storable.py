"""A request never carries a value that cannot be stored or sent back."""

import datetime as dt
import json
from http import HTTPStatus

import pytest
from django.http import HttpRequest
from ninja import Query
from pydantic import Field

from core.api.schemas import FilterSchema
from core.api.schemas import InputSchema
from core.api.schemas import storable
from core.tests.ninja.support import client_for

SURROGATE = "\ud800"


class _ChildIn(InputSchema):
    note: str


class _ThingIn(InputSchema):
    note: str = ""
    at: dt.datetime | None = None
    ratio: float = 0
    data: dict[str, object] = Field(default_factory=dict)
    child: _ChildIn | None = None


def _view(request: HttpRequest, body: _ThingIn) -> dict[str, object]:
    return {"at": body.at}


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ('{"data": {"x": NaN}}', "finite_number"),
        ('{"data": {"x": -Infinity}}', "finite_number"),
        ('{"data": {"x": 1e400}}', "finite_number"),
        ({"ratio": "NaN"}, "finite_number"),
        ({"note": "a\x00"}, "null_characters_not_allowed"),
        ({"note": SURROGATE}, "string_unicode"),
        ({"child": {"note": "\x00"}}, "null_characters_not_allowed"),
        ({"data": {"k": [{"\x00": 1}]}}, "null_characters_not_allowed"),
        ({"data": {"k": [["\x00"]]}}, "null_characters_not_allowed"),
        ({"at": "2026-01-01T00:00:00"}, "timezone_aware"),
        ({"at": "0001-01-01T00:00:00+01:00"}, "datetime_out_of_range"),
        ({"at": "9999-12-31T23:59:59-01:00"}, "datetime_out_of_range"),
    ],
    ids=[
        "nan",
        "minus-infinity",
        "number-too-large",
        "nan-string",
        "nul",
        "surrogate",
        "nested-schema",
        "dict-key",
        "nested-list",
        "naive-datetime",
        "before-year-1",
        "after-year-9999",
    ],
)
def test_an_unstorable_value_is_a_validation_error(
    body: str | dict[str, object], error: str
) -> None:
    sent = body if isinstance(body, str) else json.dumps(body)

    response = client_for(_view).post("/", body=sent.encode())

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert [item["type"] for item in response.json()["errors"]] == [error]


def test_any_other_value_is_accepted_however_deep() -> None:
    # Deeper than Python's recursion limit: the walk must not be a 500.
    value: object = ["é ✓", dt.datetime.now(dt.UTC)]
    for _ in range(5_000):
        value = [value]

    assert storable(value) is value


class _Filters(FilterSchema):
    q: str | None = None


def test_a_filter_refuses_a_nul_too() -> None:
    def view(request: HttpRequest, filters: Query[_Filters]) -> None:
        return None

    response = client_for(view).get("/?q=%00")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
