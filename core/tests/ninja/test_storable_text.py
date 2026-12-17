"""Every input schema refuses text PostgreSQL cannot store, at any depth.

A NUL (null_characters_not_allowed, Django's code and message) or a lone
surrogate (Pydantic's string_unicode) would otherwise be a 500 when the row is
saved: psycopg refuses the first and cannot encode the second. The conformance
test never generates either (allow-x00 is off, and Hypothesis sends no
surrogates), so these tests send them.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpRequest  # runtime: Ninja signature
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st
from ninja import Router
from ninja.testing import TestClient
from pydantic import Field
from pydantic_core import PydanticCustomError
from pydantic_core import PydanticKnownError

from core.api.schemas import BaseSchema
from core.api.schemas import InputSchema
from core.api.schemas import storable_text
from core.tests.ninja.support import make_api

if TYPE_CHECKING:
    from ninja.testing.client import NinjaResponse

NUL = {
    "code": "null_characters_not_allowed",
    "detail": "Null characters are not allowed.",
}
SURROGATE = "\ud800"


class _Child(InputSchema):
    note: str


class _Text(InputSchema):
    note: str = ""
    tags: list[str] = Field(default_factory=list)
    labels: dict[str, str] = Field(default_factory=dict)
    child: _Child | None = None


class _Ok(BaseSchema):
    ok: bool


def _client() -> TestClient:
    api = make_api(throttle=[])
    router = Router()

    @router.post("/text/", auth=None, response=_Ok)
    def text(request: HttpRequest, body: _Text) -> dict[str, bool]:
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def _post(body: dict[str, object]) -> NinjaResponse:
    # ninja.testing builds an HttpRequest without a Content-Type
    # (ninja/testing/client.py), and the project parser answers 415 without one.
    return _client().post("/text/", json=body, content_type="application/json")


def _errors(response: NinjaResponse, field: str) -> list[dict[str, str]]:
    assert response.status_code == HTTPStatus.BAD_REQUEST, response.content
    errors = response.json()["fields"][field]
    # A nested schema's errors nest under its field (docs/api.md#error-body).
    return errors["note"] if field == "child" else errors


def test_text_without_nul_or_surrogates_is_accepted() -> None:
    body: dict[str, object] = {
        "note": "é ✓",
        "tags": ["a"],
        "labels": {"k": "v"},
        "child": {"note": "x"},
    }
    response = _post(body)
    assert response.status_code == HTTPStatus.OK, response.content


def test_a_nul_in_a_nested_object_is_400() -> None:
    assert _errors(_post({"child": {"note": "\x00"}}), "child") == [NUL]


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({"note": SURROGATE}, "note"),
        ({"tags": [SURROGATE]}, "tags"),
    ],
)
def test_a_lone_surrogate_is_400(body: dict[str, object], field: str) -> None:
    # json.dumps writes it as the escape \ud800, which JSON allows.
    assert _errors(_post(body), field)[0]["code"] == "string_unicode"


def _nest_list(value: object) -> object:
    return [value]


def _nest_dict(value: object) -> object:
    return {"k": value}


def test_deep_nesting_is_walked_without_recursion() -> None:
    # A JSON body nested thousands deep decodes fine; the check must not be
    # the thing that fails with RecursionError (a 500). The helpers keep the
    # value typed as object: assigning the list or dict in the loop makes
    # pyrefly build an ever-deeper inferred type.
    deep: object = "ok"
    for _ in range(10_000):
        deep = _nest_list(deep)
    assert storable_text(deep) is deep
    bad: object = "a\x00b"
    for _ in range(10_000):
        bad = _nest_dict(bad)
    with pytest.raises(PydanticCustomError):
        storable_text(bad)


# Every run checks the same values, until Hypothesis is upgraded.
SAME_EXAMPLES = settings(
    max_examples=200, deadline=None, derandomize=True, database=None
)
# Storable text: no NUL and no surrogate code point.
_STORABLE = st.text(
    st.characters(exclude_categories=["Cs"], exclude_characters="\x00"),
    max_size=6,
)
_BAD = st.sampled_from(["\x00", SURROGATE, "\udfff"])


def _tree(text: st.SearchStrategy[str]) -> st.SearchStrategy[object]:
    leaves = st.none() | st.booleans() | st.integers() | text
    return st.recursive(
        leaves,
        lambda children: (
            st.lists(children, max_size=3)
            | st.tuples(children, children)
            | st.frozensets(text, max_size=3)
            | st.dictionaries(text, children, max_size=3)
        ),
        max_leaves=15,
    )


@SAME_EXAMPLES
@given(value=_tree(_STORABLE))
def test_storable_text_returns_any_storable_value_as_it_came(value: object) -> None:
    assert storable_text(value) is value


@SAME_EXAMPLES
@given(
    value=_tree(_STORABLE),
    bad=_BAD,
    where=st.sampled_from(["value", "key", "set"]),
    before=_STORABLE,
)
def test_unstorable_text_is_refused_at_any_depth(
    value: object, bad: str, where: str, before: str
) -> None:
    text = before + bad
    hidden: object = {
        "value": {"k": [value, text]},
        "key": {text: value},
        "set": [value, frozenset({text})],
    }[where]
    expected = PydanticCustomError if bad == "\x00" else PydanticKnownError
    with pytest.raises(expected):
        storable_text(hidden)
