"""docs/api.md#representation on Ninja: field types, UTC datetimes, 201 and 204.

UTCDateTime accepts RFC 3339 only, the strict types of a body take no other
JSON type (ADR 0017), decimals are strings, a 201 has its Location from the
url field, and a 204 is empty.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpRequest  # runtime: Ninja signature
from django.http import HttpResponse  # runtime: response argument
from ninja import Query
from ninja import Router
from ninja import Schema
from ninja import Status
from ninja.testing import TestClient
from pydantic import FiniteFloat
from pydantic import StrictBool
from pydantic import StrictFloat

from core.api.schemas import DATE_TIME_PATTERN
from core.api.schemas import BaseSchema
from core.api.schemas import InputSchema
from core.api.schemas import PublicId
from core.api.schemas import UTCDateTime
from core.tests.ninja.support import make_api

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

SIX_PM_UTC = dt.datetime(2026, 11, 13, 18, 0, 0, 123456, tzinfo=dt.UTC)
ITEM_URL = "http://testserver/api/v1/items/1/"


class _When(InputSchema):
    at: UTCDateTime


class _Out(BaseSchema):
    at: UTCDateTime
    price: Decimal
    url: str


class _Typed(InputSchema):
    ratio: StrictFloat
    flag: StrictBool
    at: UTCDateTime
    ref: PublicId


class _QueryIn(Schema):
    count: int
    flag: bool
    ratio: FiniteFloat
    at: UTCDateTime


class _Ok(BaseSchema):
    ok: bool


VALID: dict[str, object] = {
    "ratio": 1.5,
    "flag": True,
    "at": "2026-11-13T18:00:00Z",
    "ref": "0190F2A4-5B6C-7D8E-9F00-112233445566",
}


def _client() -> TestClient:
    api = make_api(throttle=[])
    router = Router()

    @router.post("/echo/", auth=None, response=_Out)
    def echo(request: HttpRequest, body: _When) -> dict[str, object]:
        return {"at": body.at, "price": Decimal("12.50"), "url": ITEM_URL}

    @router.get("/local/", auth=None, response=_Out)
    def local(request: HttpRequest) -> dict[str, object]:
        mexico = dt.timezone(dt.timedelta(hours=-6))
        return {
            "at": SIX_PM_UTC.astimezone(mexico),
            "price": Decimal("0.10"),
            "url": "",
        }

    @router.get("/naive/", auth=None, response=_Out)
    def naive(request: HttpRequest) -> dict[str, object]:
        # Server code can build a naive datetime: it is UTC whatever TIME_ZONE is.
        return {"at": SIX_PM_UTC.replace(tzinfo=None), "price": Decimal(0), "url": ""}

    @router.post("/items/", auth=None, response={201: _Out})
    def create(request: HttpRequest, response: HttpResponse) -> Status[_Out]:
        item = _Out(at=SIX_PM_UTC, price=Decimal(1), url=ITEM_URL)
        response["Location"] = item.url
        return Status(HTTPStatus.CREATED, item)

    @router.delete("/items/1/", auth=None, response={204: None})
    def destroy(request: HttpRequest) -> Status[None]:
        return Status(HTTPStatus.NO_CONTENT, None)

    @router.post("/typed/", auth=None, response=_Ok)
    def typed(request: HttpRequest, body: _Typed) -> dict[str, bool]:
        return {"ok": True}

    @router.get("/query/", auth=None, response=_Ok)
    def query(request: HttpRequest, params: Query[_QueryIn]) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def _post(client: TestClient, path: str, body: dict[str, object]):
    # ninja.testing builds an HttpRequest without a Content-Type
    # (ninja/testing/client.py), and the project parser answers 415 without one.
    return client.post(path, json=body, content_type="application/json")


def _field_code(response, field: str) -> str:
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    return response.json()["fields"][field][0]["code"]


def test_a_datetime_without_a_time_zone_is_400(settings: Settings) -> None:
    # RFC 3339 requires the offset; the server does not guess one (ADR 0017).
    settings.TIME_ZONE = "America/Mexico_City"
    response = _post(_client(), "/echo/", {"at": "2026-11-13T18:00:00.123456"})
    assert _field_code(response, "at") == "datetime_parsing"


def test_strict_types_accept_their_own_json_type() -> None:
    response = _post(_client(), "/typed/", VALID)
    assert response.status_code == HTTPStatus.OK, response.content
    # An integer is a number too (JSON Schema "number").
    response = _post(_client(), "/typed/", {**VALID, "ratio": 2})
    assert response.status_code == HTTPStatus.OK, response.content


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("at", 0, "datetime_type"),
        ("at", "1700000000", "datetime_parsing"),
        ("at", "2026-11-13", "datetime_parsing"),
        ("at", "2026-11-13 18:00:00Z", "datetime_parsing"),
        ("at", "2026-11-13T18:00Z", "datetime_parsing"),
        ("ref", 1, "uuid_type"),
        ("ref", "0190f2a45b6c7d8e9f00112233445566", "uuid_parsing"),
        ("ref", "{0190f2a4-5b6c-7d8e-9f00-112233445566}", "uuid_parsing"),
        ("ref", "urn:uuid:0190f2a4-5b6c-7d8e-9f00-112233445566", "uuid_parsing"),
    ],
)
def test_a_body_value_of_another_json_type_is_400(
    field: str, value: object, code: str
) -> None:
    # What Pydantic's lax mode would take, and the schema forbids (ADR 0017):
    # one row per format our types refuse. StrictFloat and StrictBool are
    # Pydantic's own, tested there.
    response = _post(_client(), "/typed/", {**VALID, field: value})
    assert _field_code(response, field) == code


QUERY = "count=2&flag=true&ratio=1.5&at=2026-11-13T18:00:00Z"


def test_query_parameters_parse_their_text() -> None:
    response = _client().get(f"/query/?{QUERY}")
    assert response.status_code == HTTPStatus.OK, response.content


@pytest.mark.parametrize(
    ("replace", "field", "code"),
    [
        ("at=2026-11-13T18:00:00Z", "at", "datetime_parsing"),
        ("ratio=1.5", "ratio", "finite_number"),
    ],
)
def test_a_query_value_that_is_not_its_type_is_400(
    replace: str, field: str, code: str
) -> None:
    bad = {"at": "at=0.5", "ratio": "ratio=nan"}[field]
    response = _client().get(f"/query/?{QUERY.replace(replace, bad)}")
    assert _field_code(response, field) == code


def test_an_offset_input_is_converted_to_utc() -> None:
    response = _post(_client(), "/echo/", {"at": "2026-11-13T12:00:00-06:00"})
    assert response.json()["at"] == "2026-11-13T18:00:00Z"


def test_output_datetimes_render_in_utc_with_z(settings: Settings) -> None:
    settings.TIME_ZONE = "America/Mexico_City"
    response = _client().get("/local/")
    # Microseconds kept (ADR 0016); DjangoJSONEncoder would cut them to ms.
    assert response.json()["at"] == "2026-11-13T18:00:00.123456Z"


def test_a_naive_server_datetime_renders_as_utc_with_z(settings: Settings) -> None:
    settings.TIME_ZONE = "America/Mexico_City"
    response = _client().get("/naive/")
    assert response.json()["at"] == "2026-11-13T18:00:00.123456Z"


def test_decimals_are_strings() -> None:
    response = _post(_client(), "/echo/", {"at": "2026-11-13T18:00:00Z"})
    assert response.json()["price"] == "12.50"


def test_create_is_201_with_location_at_the_url_field() -> None:
    response = _client().post("/items/")
    assert response.status_code == HTTPStatus.CREATED
    assert response["Location"] == ITEM_URL == response.json()["url"]


def test_destroy_is_204_with_an_empty_body() -> None:
    response = _client().delete("/items/1/")
    assert response.status_code == HTTPStatus.NO_CONTENT
    assert response.content == b""


def test_utc_datetime_is_a_date_time_string_in_the_schema() -> None:
    # A request declares the pattern the server checks; a response is any UTC
    # date-time (Ninja publishes them in validation and serialization mode).
    schema = _When.model_json_schema(mode="validation")
    assert schema["properties"]["at"] == {
        "format": "date-time",
        "pattern": f"^{DATE_TIME_PATTERN}$",
        "title": "At",
        "type": "string",
    }
    out = _Out.model_json_schema(mode="serialization")
    assert out["properties"]["at"] == {
        "format": "date-time",
        "title": "At",
        "type": "string",
    }


@pytest.mark.parametrize(
    ("sent", "echoed"),
    [
        # The extremes a request may send: an offset pushes them to years 999
        # and 9999 in UTC, both inside Python's datetime.
        ("1000-01-01T00:00:00+23:59", "0999-12-31T00:01:00Z"),
        ("9998-12-31T23:59:59-23:59", "9999-01-01T23:58:59Z"),
    ],
)
def test_a_request_year_from_1000_to_9998_converts_to_utc(
    sent: str, echoed: str
) -> None:
    response = _post(_client(), "/echo/", {"at": sent})
    assert response.status_code == HTTPStatus.OK, response.content
    assert response.json()["at"] == echoed


@pytest.mark.parametrize(
    "sent",
    # 0001-01-01T00:00:00+00:01 is year 0 in UTC, which Python's datetime
    # cannot hold: without the bound it was a 500 (OverflowError).
    ["0001-01-01T00:00:00+00:01", "0999-12-31T23:00:00Z", "9999-01-01T00:00:00Z"],
)
def test_a_request_year_outside_1000_to_9998_is_400(sent: str) -> None:
    response = _post(_client(), "/echo/", {"at": sent})
    assert _field_code(response, "at") == "datetime_parsing"
