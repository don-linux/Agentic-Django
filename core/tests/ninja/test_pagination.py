"""The page sizes that docs/api.md#pagination promises to every client."""

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.urls import path
from ninja import NinjaAPI
from ninja.pagination import paginate

if TYPE_CHECKING:
    from django.test import Client

pytestmark = pytest.mark.urls(__name__)

api = NinjaAPI(urls_namespace="test-pagination")


@api.get("/numbers/", response=list[int])
@paginate
def _numbers(request: object) -> list[int]:
    return list(range(101))


urlpatterns = [path("paged/", api.urls)]


@pytest.mark.parametrize(("query", "size"), [({}, 20), ({"page_size": 101}, 100)])
def test_a_page_has_20_items_and_100_at_most(
    client: Client, query: dict[str, int], size: int
) -> None:
    page = client.get("/paged/numbers/", query)

    assert page.status_code == HTTPStatus.OK
    assert page.json() == {"items": list(range(size)), "count": 101}
