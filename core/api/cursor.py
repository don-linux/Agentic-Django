"""
Cursor pagination: Ninja's CursorPagination, by -public_id, with a 404 for a
cursor the server did not issue.

pyright checks this module in standard mode, not strict: Ninja types the
queryset of CursorPagination.paginate_queryset as a bare QuerySet
(django-ninja 1.8.0 ninja/pagination.py), so the two super() calls have a
partially unknown type that no annotation here can change
(docs/typing.md#permanent). See docs/api.md#pagination.
"""

from __future__ import annotations

from typing import Any
from typing import override

from django.db.models import QuerySet
from django.http import Http404
from django.http import HttpRequest
from ninja import Field
from ninja.errors import ValidationError
from ninja.pagination import CursorPagination as NinjaCursorPagination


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
