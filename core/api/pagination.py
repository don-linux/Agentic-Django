"""
Page-number pagination: Ninja's PageNumberPagination, with a cap on page.

A page-number list answers Ninja's {items, count}: 20 items per page by
default (NINJA_PAGINATION_PER_PAGE), at most 100 (NINJA_MAX_PER_PAGE_SIZE),
and page at most MAX_PAGE, since every page runs COUNT(*) and OFFSET. A page
past the last one is a 200 with no items, as in Ninja. page and page_size are
validated by the Input schema: a value that is not a whole number in range is
a 400 under fields. See docs/api.md#pagination,
https://django-ninja.dev/guide/pagination/ and django-ninja 1.8.0
ninja/pagination.py.
"""

from __future__ import annotations

from ninja import Field
from ninja.pagination import PageNumberPagination as NinjaPageNumberPagination

# The deepest page a page-number list serves (docs/DECISIONS.md#api-contract).
MAX_PAGE = 1000


# Ninja's page and page_size, with page capped at MAX_PAGE. A comment, not a
# docstring: Pydantic would publish a docstring as the component's description.
class PageNumberIn(NinjaPageNumberPagination.Input):
    page: int = Field(1, ge=1, le=MAX_PAGE)


class PageNumberPagination(NinjaPageNumberPagination):
    """Ninja's PageNumberPagination, with the page cap of PageNumberIn."""

    Input = PageNumberIn
