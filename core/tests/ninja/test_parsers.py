from __future__ import annotations

import json
import math
from http import HTTPStatus
from typing import NoReturn

import pytest
from django.core.exceptions import RequestDataTooBig
from django.http import HttpRequest
from django.test import Client
from django.test import RequestFactory
from django.urls import reverse
from hypothesis import assume
from hypothesis import example
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st

from core.api.api import api
from core.api.parsers import JSONParser


@pytest.mark.django_db
def test_a_multipart_body_is_415(user_client: Client) -> None:
    response = user_client.patch(reverse("api:users_me_update"), data={"name": "Ada"})
    assert response.status_code == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
    assert response.json()["code"] == "unsupported_media_type"


# Every run checks the same bodies, until Hypothesis is upgraded.
SAME_EXAMPLES = settings(
    max_examples=200, deadline=None, derandomize=True, database=None
)
_FINITE = st.floats(allow_nan=False, allow_infinity=False)
_LEAVES = st.none() | st.booleans() | st.integers() | _FINITE | st.text(max_size=8)
# JSON values: a tree of objects and arrays over finite leaves.
_JSON = st.recursive(
    _LEAVES,
    lambda children: (
        st.lists(children, max_size=4)
        | st.dictionaries(st.text(max_size=4), children, max_size=4)
    ),
    max_leaves=20,
)
# What RFC 8259 leaves out: the tokens json.dumps writes for non-finite floats,
# and a number too large for a double, which would become infinity.
_NON_FINITE_TOKENS = st.sampled_from(
    ["NaN", "Infinity", "-Infinity", "1e400", "-1e400"]
)
_MARK = "__non_finite__"
_NON_FINITE = st.sampled_from([math.nan, math.inf, -math.inf])


def _tree(leaf: st.SearchStrategy[object]) -> st.SearchStrategy[object]:
    return st.recursive(
        _LEAVES | leaf,
        lambda children: (
            st.lists(children, max_size=4)
            | st.dictionaries(st.text(max_size=4), children, max_size=4)
        ),
        max_leaves=20,
    )


def _parse(rf: RequestFactory, body: str) -> object:
    request = rf.post("/", data=body, content_type="application/json")
    return JSONParser().parse_body(request)


@SAME_EXAMPLES
@given(value=st.dictionaries(st.text(max_size=4), _JSON, max_size=4))
@example(value={"n": 1.5e308, "i": 10**23})
def test_the_parser_reads_every_finite_json_body_as_written(
    value: dict[str, object],
) -> None:
    assert _parse(RequestFactory(), json.dumps(value)) == value


@SAME_EXAMPLES
@given(value=_tree(st.just(_MARK)), token=_NON_FINITE_TOKENS, data=st.data())
def test_the_parser_refuses_a_non_finite_number_at_any_depth(
    value: object, token: str, data: st.DataObject
) -> None:
    body = json.dumps({"v": value, "last": _MARK})
    marks = [i for i in range(len(body)) if body.startswith(f'"{_MARK}"', i)]
    at = data.draw(st.sampled_from(marks))
    body = body[:at] + token + body[at + len(_MARK) + 2 :]
    with pytest.raises(ValueError, match="not JSON compliant"):
        _parse(RequestFactory(), body)


@pytest.mark.django_db
def test_an_infinite_number_in_a_body_is_a_parse_error(user_client: Client) -> None:
    response = user_client.patch(
        reverse("api:users_me_update"),
        data='{"name": 1e400}',
        content_type="application/json",
    )
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "parse_error"


@SAME_EXAMPLES
@given(value=_tree(_NON_FINITE))
def test_the_renderer_refuses_a_non_finite_number_at_any_depth(
    value: object,
) -> None:
    # json.dumps would write a bare NaN or Infinity token, which is not JSON.
    assume("NaN" in json.dumps(value) or "Infinity" in json.dumps(value))
    tree = {"v": value}
    with pytest.raises(ValueError, match="not JSON compliant"):
        api.renderer.render(RequestFactory().get("/"), tree, response_status=200)


def test_json_parser_lets_request_data_too_big_through(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def boom(_request: HttpRequest) -> NoReturn:
        raise RequestDataTooBig

    monkeypatch.setattr(HttpRequest, "body", property(boom))
    with pytest.raises(RequestDataTooBig):
        JSONParser().parse_body(RequestFactory().post("/"))
