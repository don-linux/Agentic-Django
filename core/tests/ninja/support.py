"""A throwaway API with one view, for the tests that need Django Ninja itself."""

import itertools
from typing import TYPE_CHECKING

from ninja import NinjaAPI
from ninja.constants import NOT_SET
from ninja.testing import TestClient

from core.api.exceptions import register_exception_handlers

if TYPE_CHECKING:
    from collections.abc import Callable

    from ninja.throttling import BaseThrottle

_numbers = itertools.count()


def client_for(
    view: Callable[..., object],
    *,
    response: object = NOT_SET,
    throttle: list[BaseThrottle] | None = None,
) -> TestClient:
    """Serve view at POST and GET /, with the project's error handlers."""
    api = NinjaAPI(
        urls_namespace=f"test-{next(_numbers)}",
        throttle=throttle or [],
    )
    register_exception_handlers(api)
    api.api_operation(["GET", "POST"], "/", response=response)(view)
    return TestClient(api)
