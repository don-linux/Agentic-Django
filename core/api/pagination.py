"""Ninja's page-number pagination, with a cap on the page number.

Without the cap, a page such as 10**18 overflows PostgreSQL's bigint OFFSET and
is a 500. See docs/api.md#pagination and https://django-ninja.dev/guide/pagination/.
"""

from ninja import Field
from ninja.pagination import PageNumberPagination as NinjaPageNumberPagination

MAX_PAGE = 2**31 - 1


class PageNumberPagination(NinjaPageNumberPagination):
    class Input(NinjaPageNumberPagination.Input):
        page: int = Field(1, ge=1, le=MAX_PAGE)
