"""Standalone list views over User, shared by the pagination tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.db.models import QuerySet
from django.http import HttpRequest
from ninja import NinjaAPI
from ninja import Router
from ninja import Schema
from ninja.pagination import paginate
from ninja.testing import TestClient

from apps.users.models import User
from core.api.api import build_api
from core.api.pagination import PageNumberPagination

if TYPE_CHECKING:
    from ninja.testing.client import NinjaResponse


class EmailOut(Schema):
    email: str


def page_number_api(*, bare: bool = False) -> NinjaAPI:
    """A list paginated by PageNumberPagination, or by a bare @paginate."""
    api = build_api(urls_namespace="pag-page-number", auth=None, throttle=[])
    router = Router()

    if bare:

        @router.get("/", response=list[EmailOut], auth=None)
        @paginate
        def bare_listing(request: HttpRequest) -> QuerySet[User]:
            return User.objects.order_by("pk")

    else:

        @router.get("/", response=list[EmailOut], auth=None)
        @paginate(PageNumberPagination)
        def listing(request: HttpRequest) -> QuerySet[User]:
            return User.objects.order_by("pk")

    api.add_router("/", router)
    return api


def list_page(api: NinjaAPI, query: str = "") -> NinjaResponse:
    return TestClient(api).get(f"/{query}")


def create_users(count: int) -> None:
    User.objects.bulk_create(User(email=f"user{n}@example.com") for n in range(count))
