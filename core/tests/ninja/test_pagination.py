from __future__ import annotations

from http import HTTPStatus

import pytest

from core.api.pagination import MAX_PAGE
from core.tests.ninja.pagination_views import _create_users
from core.tests.ninja.pagination_views import _list
from core.tests.ninja.pagination_views import page_number_api

pytestmark = pytest.mark.django_db

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def test_page_size_is_20_by_default_and_at_most_100() -> None:
    _create_users(MAX_PAGE_SIZE + 1)

    default = _list(page_number_api())
    capped = _list(page_number_api(), "?page_size=500")

    assert len(default.json()["items"]) == DEFAULT_PAGE_SIZE
    assert len(capped.json()["items"]) == MAX_PAGE_SIZE


@pytest.mark.parametrize("api", [page_number_api])
def test_a_page_past_the_cap_is_a_400(api) -> None:
    # The cap is ours; ge=1 is Ninja's own and the whole-number check Pydantic's.
    # The schema test below pins minimum 1, and the HTTP suite the 400's shape.
    response = _list(api(), f"?page={MAX_PAGE + 1}")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.json()
    assert body["code"] == "validation_error"
    assert [item["code"] for item in body["fields"]["page"]] == ["less_than_equal"]
