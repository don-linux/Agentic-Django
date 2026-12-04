from __future__ import annotations

from http import HTTPStatus

import pytest
from django.core.exceptions import RequestDataTooBig
from django.http import HttpRequest
from django.test import RequestFactory
from django.urls import reverse
from ninja import Router
from ninja import Schema
from ninja.testing import TestClient

from core.api.api import api
from core.api.parsers import JSONParser
from core.tests.ninja.support import make_api


@pytest.mark.django_db
def test_a_multipart_body_is_415(user_client) -> None:
    response = user_client.patch(reverse("api:users_me_update"), data={"name": "Ada"})
    assert response.status_code == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    assert response.json()["code"] == "unsupported_media_type"


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e400", "-1e400"])
def test_the_parser_rejects_non_finite_numbers(rf, value: str) -> None:
    # RFC 8259, section 6: JSON numbers have no NaN or Infinity. 1e400 is a
    # valid JSON number, but too large for a double: it would be infinity.
    request = rf.post("/", data=f'{{"n": {value}}}', content_type="application/json")
    with pytest.raises(ValueError, match="not JSON compliant"):
        JSONParser().parse_body(request)


def test_the_parser_keeps_finite_numbers(rf) -> None:
    # The negative case: a large but finite number and a big integer parse.
    body = '{"n": 1.5e308, "i": 100000000000000000000000}'
    request = rf.post("/", data=body, content_type="application/json")
    assert JSONParser().parse_body(request) == {"n": 1.5e308, "i": 10**23}


@pytest.mark.django_db
def test_an_infinite_number_in_a_body_is_a_parse_error(user_client) -> None:
    response = user_client.patch(
        reverse("api:users_me_update"),
        data='{"name": 1e400}',
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "parse_error"


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_the_renderer_refuses_non_finite_numbers(rf, value: float) -> None:
    # json.dumps would write a bare NaN or Infinity token, which is not JSON.
    with pytest.raises(ValueError, match="not JSON compliant"):
        api.renderer.render(rf.get("/"), {"n": value}, response_status=200)


def test_the_default_json_parser_is_the_template_one() -> None:
    assert isinstance(api.parser, JSONParser)


def test_json_parser_lets_request_data_too_big_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(self):
        raise RequestDataTooBig

    monkeypatch.setattr(HttpRequest, "body", property(boom))
    with pytest.raises(RequestDataTooBig):
        JSONParser().parse_body(RequestFactory().post("/"))


class _NumberIn(Schema):
    value: float


def _number_client() -> TestClient:
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.post("/number/", auth=None)
    def number(request, payload: _NumberIn):
        return {"value": payload.value}

    api.add_router("/", router)
    return TestClient(api)


@pytest.mark.parametrize(
    ("body", "content_type", "status", "content"),
    [
        # A number too large for a double: the project parser refuses it.
        ('{"value": 1e400}', "application/json", HTTPStatus.BAD_REQUEST, None),
        ('{"value": 1.5}', "text/plain", HTTPStatus.UNSUPPORTED_MEDIA_TYPE, None),
        # The largest doubles still parse, and the renderer writes compact JSON.
        (
            '{"value": 1.5e308}',
            "application/json",
            HTTPStatus.OK,
            b'{"value":1.5e+308}',
        ),
    ],
)
def test_a_test_api_parses_and_renders_like_the_project_api(
    body: str, content_type: str, status: HTTPStatus, content: bytes | None
) -> None:
    response = _number_client().post("/number/", body=body, content_type=content_type)

    assert response.status_code == status
    if content is not None:
        assert response.content == content
