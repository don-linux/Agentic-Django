"""Support helpers for tests/ninja (not a test module)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ninja.testing import TestClient

from core.api.api import build_api
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Sequence

    from django.http import HttpRequest
    from ninja import NinjaAPI
    from ninja.testing.client import NinjaResponse
    from ninja.throttling import BaseThrottle

    from apps.users.models import User


def make_api(
    *,
    throttle: list[BaseThrottle] | None = None,
    auth: Sequence[Callable[[HttpRequest], object]] | None = None,
) -> NinjaAPI:
    # Built as the project API is, so tests see its parser, renderer and error
    # mapping (core.api.api.build_api).
    return build_api(
        urls_namespace=f"ninja-test-{id(object())}",
        auth=auth,
        throttle=throttle or [AnonThrottle(), UserThrottle()],
    )


def client_get(
    api: NinjaAPI,
    path: str = "/throttled/",
    *,
    remote_addr: str = "198.51.100.10",
    xff: str | None = None,
    user: User | None = None,
) -> NinjaResponse:
    headers: dict[str, str] = {}
    if xff is not None:
        headers["X-Forwarded-For"] = xff
    # TestClient uses the META-like headers; REMOTE_ADDR via client_ip or headers.
    client = TestClient(api)
    if user is not None:
        return client.get(
            path, headers=headers, user=user, META={"REMOTE_ADDR": remote_addr}
        )
    return client.get(path, headers=headers, META={"REMOTE_ADDR": remote_addr})
