from __future__ import annotations

from http import HTTPStatus

import pytest

from config.api import api as project_api
from core.api.pagination import MAX_PAGE
from core.tests.ninja.pagination_views import _create_users
from core.tests.ninja.pagination_views import _list
from core.tests.ninja.pagination_views import default_api
from core.tests.ninja.pagination_views import page_number_api

pytestmark = pytest.mark.django_db

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def test_a_page_number_list_answers_items_and_count() -> None:
    total, page_size = 3, 2
    _create_users(total)

    response = _list(page_number_api(), f"?page_size={page_size}")

    assert response.status_code == HTTPStatus.OK
    assert set(response.json()) == {"items", "count"}
    assert response.json()["count"] == total
    assert len(response.json()["items"]) == page_size


def test_a_page_past_the_last_one_is_an_empty_200() -> None:
    total = 3
    _create_users(total)

    response = _list(page_number_api(), "?page=999")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": [], "count": total}


def test_page_size_is_20_by_default_and_at_most_100() -> None:
    _create_users(MAX_PAGE_SIZE + 1)

    default = _list(page_number_api())
    capped = _list(page_number_api(), "?page_size=500")

    assert len(default.json()["items"]) == DEFAULT_PAGE_SIZE
    assert len(capped.json()["items"]) == MAX_PAGE_SIZE


@pytest.mark.parametrize(
    ("page", "error"),
    [
        ("0", "greater_than_equal"),
        ("abc", "int_parsing"),
        ("", "int_parsing"),
        (str(MAX_PAGE + 1), "less_than_equal"),
    ],
)
@pytest.mark.parametrize("api", [page_number_api, default_api])
def test_page_is_a_whole_number_from_1_to_1000(api, page: str, error: str) -> None:
    response = _list(api(), f"?page={page}")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.json()
    assert body["code"] == "validation_error"
    assert [item["code"] for item in body["fields"]["page"]] == [error]


@pytest.mark.parametrize("api", [page_number_api, default_api])
def test_the_deepest_page_is_served(api) -> None:
    _create_users(1)

    response = _list(api(), f"?page={MAX_PAGE}")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {"items": [], "count": 1}


def _paged_operations() -> list[dict]:
    schema = project_api.get_openapi_schema()
    return [
        operation
        for item in schema["paths"].values()
        for operation in item.values()
        if any(parameter["name"] == "page" for parameter in operation["parameters"])
    ]


def test_every_page_parameter_publishes_the_cap() -> None:
    operations = _paged_operations()

    assert operations
    for operation in operations:
        (page,) = [p for p in operation["parameters"] if p["name"] == "page"]
        assert page["schema"]["minimum"] == 1
        assert page["schema"]["maximum"] == MAX_PAGE


def test_every_page_number_list_answers_one_items_and_count_envelope() -> None:
    components = project_api.get_openapi_schema()["components"]["schemas"]

    def component(schema: dict) -> dict:
        return components[schema["$ref"].rsplit("/", 1)[1]]

    for operation in _paged_operations():
        content = operation["responses"][200]["content"]["application/json"]
        page = component(content["schema"])
        assert set(page["properties"]) == {"items", "count"}
        item = component(page["properties"]["items"]["items"])
        # No paginated page inside a page: @paginate applied once.
        assert not {"items", "count"} <= set(item["properties"])
