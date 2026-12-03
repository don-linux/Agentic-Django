from __future__ import annotations

import uuid
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from apps.users.models import User
from config.api import api as project_api
from core.api.cursor import LimitCursorPagination
from core.api.pagination import MAX_PAGE
from core.cache import invalidate
from core.tests.ninja.pagination_views import _alist
from core.tests.ninja.pagination_views import _create_users
from core.tests.ninja.pagination_views import _list
from core.tests.ninja.pagination_views import cached_count_api
from core.tests.ninja.pagination_views import cursor_api
from core.tests.ninja.pagination_views import default_api
from core.tests.ninja.pagination_views import page_number_api

if TYPE_CHECKING:
    from conftest import CacheWrites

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


@pytest.mark.parametrize("api", [page_number_api, cached_count_api])
def test_page_size_is_20_by_default_and_at_most_100(api) -> None:
    _create_users(MAX_PAGE_SIZE + 1)

    default = _list(api())
    capped = _list(api(), "?page_size=500")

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
@pytest.mark.parametrize("api", [page_number_api, cached_count_api, default_api])
def test_page_is_a_whole_number_from_1_to_1000(api, page: str, error: str) -> None:
    response = _list(api(), f"?page={page}")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.json()
    assert body["code"] == "validation_error"
    assert [item["code"] for item in body["fields"]["page"]] == [error]


@pytest.mark.parametrize("api", [page_number_api, cached_count_api, default_api])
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


def test_cursor_pagination_follows_next_links_without_a_count() -> None:
    _create_users(3)
    newest_first = list(
        User.objects.order_by("-public_id").values_list("email", flat=True)
    )
    api = cursor_api()

    first = _list(api, "?page_size=2").json()
    cursor = first["next"].split("?", 1)[1]
    second = _list(api, f"?{cursor}").json()

    assert "count" not in first
    assert first["previous"] is None
    emails = [row["email"] for row in first["results"] + second["results"]]
    assert emails == newest_first
    assert second["next"] is None


def test_cursor_pagination_orders_by_public_id_not_by_pk() -> None:
    # public_id is a uuid7 and grows with the pk, so give the rows public_ids in
    # the opposite order: only -public_id, not Ninja's default -pk, lists them
    # by ascending pk.
    _create_users(3)
    by_pk = list(User.objects.order_by("pk").values_list("pk", "email"))
    for position, (pk, _email) in enumerate(by_pk):
        reversed_id = uuid.UUID(int=len(by_pk) - position)
        User.objects.filter(pk=pk).update(public_id=reversed_id)
    api = cursor_api()

    first = _list(api, "?page_size=2").json()
    second = _list(api, f"?{first['next'].split('?', 1)[1]}").json()

    emails = [row["email"] for row in first["results"] + second["results"]]
    assert emails == [email for _pk, email in by_pk]


def test_cursor_parameter_is_documented_in_the_schema() -> None:
    fields = set(LimitCursorPagination.Input.model_fields)
    assert {"cursor", "page_size"} <= fields
    assert LimitCursorPagination.Input.__name__ == "CursorIn"


@pytest.mark.parametrize("page_size", ["0", "-1", "abc"])
def test_a_cursor_page_size_below_1_is_a_400(page_size: str) -> None:
    # Ninja's own cursor input would clamp it to 1.
    response = _list(cursor_api(), f"?page_size={page_size}")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "validation_error"
    assert list(response.json()["fields"]) == ["page_size"]


def _counts(queries: list[dict[str, str]]) -> int:
    return sum("COUNT(" in query["sql"] for query in queries)


@pytest.mark.parametrize("call", [_list, _alist])
def test_cached_count_runs_the_count_once_per_query(
    cache_writes: CacheWrites,
    django_assert_num_queries,
    call,
) -> None:
    total, page_size = 3, 2
    _create_users(total)
    api = cached_count_api(is_async=call is _alist)

    with cache_writes(), django_assert_num_queries(2) as first:
        response = call(api)
    with django_assert_num_queries(1) as second:
        cached = call(api, f"?page_size={page_size}")

    assert _counts(first.captured_queries) == 1
    assert _counts(second.captured_queries) == 0
    assert response.json()["count"] == cached.json()["count"] == total
    assert len(cached.json()["items"]) == page_size


def test_cached_count_is_counted_again_after_an_invalidation(
    cache_writes: CacheWrites,
    django_assert_num_queries,
) -> None:
    before = 2
    _create_users(before)
    api = cached_count_api()
    with cache_writes():
        _list(api)
    User.objects.bulk_create([User(email="late0@example.com")])

    assert _list(api).json()["count"] == before

    with cache_writes():
        invalidate("users.user")
    with django_assert_num_queries(2) as recount:
        response = _list(api)

    assert _counts(recount.captured_queries) == 1
    assert response.json()["count"] == before + 1


def test_cached_count_is_per_query(cache_writes: CacheWrites) -> None:
    users = 2
    _create_users(users)
    User.objects.create(email="staff@example.com", is_staff=True)
    everyone_api = cached_count_api()
    with cache_writes():
        everyone = _list(everyone_api)

    staff_api = cached_count_api(
        lambda: User.objects.filter(is_staff=True).order_by("pk")
    )
    staff = _list(staff_api)

    assert everyone.json()["count"] == users + 1
    assert staff.json()["count"] == 1


def test_cached_count_of_an_empty_queryset_runs_no_query(
    django_assert_num_queries,
) -> None:
    _create_users(2)
    api = cached_count_api(User.objects.none)

    with django_assert_num_queries(0):
        response = _list(api)

    assert response.json() == {"items": [], "count": 0}


@pytest.mark.parametrize("call", [_list, _alist])
def test_cached_count_pages_a_plain_list(call) -> None:
    # Ninja's paginators take a list as well as a queryset.
    users, page_size = 3, 2
    _create_users(users)
    # Read before the view runs: an async view cannot run the sync ORM.
    rows = list(User.objects.order_by("pk"))
    api = cached_count_api(lambda: rows, is_async=call is _alist)

    response = call(api, f"?page_size={page_size}&page=2")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        "items": [{"email": "user2@example.com"}],
        "count": users,
    }


def test_an_empty_queryset_is_an_empty_page_on_any_page() -> None:
    api = cached_count_api(User.objects.none)

    for page in ("1", "2"):
        response = _list(api, f"?page={page}")
        assert response.status_code == HTTPStatus.OK
        assert response.json() == {"items": [], "count": 0}
