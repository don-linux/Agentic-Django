"""Standalone list views over User, shared by the pagination tests."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ninja import NinjaAPI
from ninja import Router
from ninja import Schema
from ninja.pagination import paginate
from ninja.testing import TestClient

from apps.users.models import User
from core.api.api import build_api
from core.api.pagination import PageNumberPagination

if TYPE_CHECKING:
    from collections.abc import Callable


class EmailOut(Schema):
    email: str


def _api(
    pagination: type | None, queryset: Callable[[], object], *, namespace: str
) -> NinjaAPI:
    api = build_api(urls_namespace=namespace, auth=None, throttle=[])
    router = Router()
    # paginate() with no class uses NINJA_PAGINATION_CLASS.
    paginator = paginate() if pagination is None else paginate(pagination)

    @router.get("/", response=list[EmailOut], auth=None)
    @paginator
    def listing(request):
        return queryset()

    api.add_router("/", router)
    return api


def _list(api: NinjaAPI, query: str = ""):
    return TestClient(api).get(f"/{query}")


def _create_users(count: int) -> None:
    User.objects.bulk_create(User(email=f"user{n}@example.com") for n in range(count))


def _by_pk() -> object:
    return User.objects.order_by("pk")


def page_number_api() -> NinjaAPI:
    return _api(PageNumberPagination, _by_pk, namespace="pag-page-number")


def default_api() -> NinjaAPI:
    return _api(None, _by_pk, namespace="pag-default")
