"""Ninja validates the whole request before the view looks an object up."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any
from uuid import UUID

from django.http import Http404
from django.http import HttpRequest  # runtime: Ninja signature
from django.http import HttpResponse  # runtime: response argument
from ninja import Router
from ninja import Schema
from ninja.testing import TestClient

from core.tests.ninja.support import make_api


class _Body(Schema):
    title: str


_seen: list[UUID] = []


def _lookup_api() -> TestClient:
    _seen.clear()
    api = make_api(throttle=[])
    router = Router()

    @router.patch("/things/{uuid:thing_id}/", auth=None)
    def update(
        request: HttpRequest,
        thing_id: UUID,
        q: int,
        body: _Body,
        response: HttpResponse,
    ) -> dict[str, Any]:
        # The view's own lookup, as apps/users/api/views.py does.
        _seen.append(thing_id)
        if thing_id != UUID(int=1):
            raise Http404
        response["X-Seen"] = "1"
        return {"q": q, "title": body.title}

    api.add_router("/", router)
    return TestClient(api)


def _patch(client: TestClient, path: str, body: object) -> Any:
    # ninja.testing builds an HttpRequest without a Content-Type
    # (ninja/testing/client.py), and the project parser answers 415 without one.
    return client.patch(path, json=body, content_type="application/json")


def test_an_invalid_body_is_400_before_the_view_looks_the_object_up() -> None:
    # Ninja validates path, query and body together before calling the view.
    response = _patch(_lookup_api(), f"/things/{UUID(int=2)}/?q=1", {"title": 1})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert _seen == []
