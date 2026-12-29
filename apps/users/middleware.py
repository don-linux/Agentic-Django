from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from apps.users.signals import log_security_event
from apps.users.signals import public_id

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest
    from django.http import HttpResponseBase


class PermissionDeniedLogMiddleware:
    """
    Log a security event for every 403 (docs/security.md#security-events).

    Ninja, a failed CSRF check and Django's PermissionDenied all end as one, so this
    watches the status instead of each place that refuses.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        response = self.get_response(request)
        if response.status_code == HTTPStatus.FORBIDDEN:
            # No `user` when a middleware refused before AuthenticationMiddleware.
            user = getattr(request, "user", None)
            log_security_event("permission_denied", user_id=public_id(user))
        return response
