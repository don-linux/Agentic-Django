"""
List pagination: Ninja's PageNumberPagination and CursorPagination, with caps.

A page-number list answers Ninja's {items, count}: 20 items per page by
default (NINJA_PAGINATION_PER_PAGE), at most 100 (NINJA_MAX_PER_PAGE_SIZE),
and page at most MAX_PAGE, since every page runs COUNT(*) and OFFSET. A page
past the last one is a 200 with no items, as in Ninja. page and page_size are
validated by the Input schema: a value that is not a whole number in range is
a 400 under fields. CachedCountPageNumberPagination caches the count;
LimitCursorPagination orders by -public_id and answers 404 for a cursor the
server did not issue. See docs/api.md#pagination,
https://django-ninja.dev/guide/pagination/ and django-ninja 1.8.0
ninja/pagination.py.
"""

from __future__ import annotations

from typing import Any
from typing import override

from asgiref.sync import sync_to_async
from django.core.exceptions import EmptyResultSet
from django.db.models import QuerySet
from django.http import Http404
from django.http import HttpRequest
from ninja import Field
from ninja.errors import ValidationError
from ninja.pagination import CursorPagination as NinjaCursorPagination
from ninja.pagination import PageNumberPagination as NinjaPageNumberPagination

from core.cache import read_through

# The deepest page a page-number list serves (ADR 0021).
MAX_PAGE = 1000
COUNT_TTL = 60


# Ninja's page and page_size, with page capped at MAX_PAGE. A comment, not a
# docstring: Pydantic would publish a docstring as the component's description.
class PageNumberIn(NinjaPageNumberPagination.Input):
    page: int = Field(1, ge=1, le=MAX_PAGE)


class PageNumberPagination(NinjaPageNumberPagination):
    """Ninja's PageNumberPagination, with the page cap of PageNumberIn."""

    Input = PageNumberIn


def _page_size(paginator: NinjaPageNumberPagination, requested: int | None) -> int:
    # As Ninja's PageNumberPagination: the default, or the request's value cut
    # to max_page_size.
    if requested is None:
        return paginator.page_size
    return min(requested, paginator.max_page_size)


def _cached_count(queryset: QuerySet[Any] | list[Any]) -> int:
    """COUNT(*) of queryset, cached per query for COUNT_TTL seconds."""
    if isinstance(queryset, list):
        # Ninja's paginators also take a list (PaginationBase._items_count):
        # there is no query to count or to key the cache on.
        return len(queryset)
    try:
        sql = str(queryset.query)
    except EmptyResultSet:
        # The query can match nothing (none(), an empty __in): no SQL to run.
        return 0
    return read_through(
        queryset.model._meta.label_lower,
        "count",
        sql,
        ttl=COUNT_TTL,
        loader=queryset.count,
    )


class CachedCountPageNumberPagination(PageNumberPagination):
    """Page numbers with the total cached for a minute (opt-in, large tables)."""

    @override
    def paginate_queryset(
        self,
        queryset: QuerySet[Any] | list[Any],
        pagination: NinjaPageNumberPagination.Input,
        request: HttpRequest,
        **params: Any,
    ) -> dict[str, Any]:
        page_size = _page_size(self, pagination.page_size)
        offset = (pagination.page - 1) * page_size
        return {
            self.items_attribute: queryset[offset : offset + page_size],
            "count": _cached_count(queryset),
        }

    @override
    async def apaginate_queryset(
        self,
        queryset: QuerySet[Any] | list[Any],
        pagination: NinjaPageNumberPagination.Input,
        request: HttpRequest,
        **params: Any,
    ) -> dict[str, Any]:
        page_size = _page_size(self, pagination.page_size)
        offset = (pagination.page - 1) * page_size
        if isinstance(queryset, list):
            items = queryset[offset : offset + page_size]
        else:
            items = [item async for item in queryset[offset : offset + page_size]]
        # The cache and COUNT(*) are synchronous (core.cache.read_through).
        count = await sync_to_async(_cached_count)(queryset)
        return {self.items_attribute: items, "count": count}


# Ninja's cursor and page_size, with page_size at least 1 (a comment, as on
# PageNumberIn).
class CursorIn(NinjaCursorPagination.Input):
    # Ninja clamps a page_size below 1 to 1; ge=1 makes it a 400 under
    # fields.page_size, as on a page-number list.
    cursor: str | None = Field(
        default=None,
        description="The page to read, from a next or previous link.",
    )
    page_size: int | None = Field(default=None, ge=1)


class LimitCursorPagination(NinjaCursorPagination):
    """
    Cursor pagination for large or append-heavy lists, by -public_id.

    Opt-in. A model without public_id needs its own unique, indexed ordering.
    """

    Input = CursorIn

    def __init__(
        self,
        page_size: int = 20,
        max_page_size: int = 100,
        ordering: tuple[str, ...] = ("-public_id",),
        **kwargs: Any,
    ) -> None:
        # Ninja's default is ("-pk",): the cursor would carry the integer pk.
        super().__init__(
            page_size=page_size,
            max_page_size=max_page_size,
            ordering=ordering,
            **kwargs,
        )

    # Ninja raises ValidationError([{"cursor": "Invalid Cursor"}]) for a cursor
    # that does not decode, and for one whose position the ordering field cannot
    # take (django-ninja 1.8.0 ninja/pagination.py). The schema accepts any
    # string as a cursor, so that is a 404 (docs/api.md#pagination).
    @override
    def paginate_queryset(
        self,
        queryset: QuerySet[Any],
        pagination: NinjaCursorPagination.Input,
        request: HttpRequest,
        **params: Any,
    ) -> Any:
        try:
            return super().paginate_queryset(queryset, pagination, request, **params)
        except ValidationError:
            raise Http404 from None

    @override
    async def apaginate_queryset(
        self,
        queryset: QuerySet[Any],
        pagination: NinjaCursorPagination.Input,
        request: HttpRequest,
        **params: Any,
    ) -> Any:
        try:
            return await super().apaginate_queryset(
                queryset, pagination, request, **params
            )
        except ValidationError:
            raise Http404 from None
