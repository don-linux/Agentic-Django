"""
Every refused request (403), announced to whoever logs security events.

Ninja's permission errors, a failed CSRF check, the staff-only API docs and
Django's own PermissionDenied all end as a 403 response, so this middleware
watches the status instead of each place that refuses. core does not know the
user model: apps.users.signals turns the signal into a security event with the
account's public id (docs/security.md#security-events).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.dispatch import Signal

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest
    from django.http import HttpResponseBase

# Sent with `request`, the refused request, after its response is built.
access_denied = Signal()


class AccessDeniedMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        response = self.get_response(request)
        if response.status_code == HTTPStatus.FORBIDDEN:
            access_denied.send(sender=type(self), request=request)
        return response
