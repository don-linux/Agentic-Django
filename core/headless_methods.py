"""
The method check of allauth's headless routes, before allauth reads the body.

allauth's REST views validate the JSON body of every request that is not a GET
before Django's View.dispatch looks at the method (allauth.headless.internal.
restkit.views.RESTView.handle in 65.23). So a PUT, PATCH or DELETE sent to a
route that only takes POST ran the route's input: a login checked the password,
logged a failure and counted it in the rate limits, then answered 400 or 405
depending on the password. OPTIONS did the same and answered 400, 409 or 429
instead of the methods. A route whose dispatch reads state only some methods set
answered 500 (account/phone), and so did a HEAD there, which allauth also
treats as a request with a body.

This middleware answers those requests the way Django's View does once it gets
to the method, but first: a method the view does not implement is 405 with
Allow, and OPTIONS is 200 with Allow and no body, before allauth runs and
before authentication, and HEAD runs the GET, as under /api/v1/
(docs/api.md#head-options-and-405).
The 405 body is the template's error body, like the 404 of an unknown
/_allauth/ path. A CORS preflight never gets here: django-cors-headers answers
it first. See docs/api.md#out-of-scope-_allauth.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.http import HttpResponse
from django.urls import Resolver404
from django.urls import resolve
from django.views.generic import View

from core.api.negotiation import METHOD_NOT_ALLOWED_DETAIL
from core.errors import METHOD_NOT_ALLOWED_CODE
from core.errors import json_error

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest
    from django.http import HttpResponseBase

ALLAUTH_PREFIX = "/_allauth/"


def allowed_methods(view_class: type[View]) -> list[str]:
    """The methods view_class answers, in the order Django's View lists them.

    Django's View.setup() serves HEAD with get() when the view has no head().
    """
    return [
        method.upper()
        for method in View.http_method_names
        if hasattr(view_class, method)
        or (method == "head" and hasattr(view_class, "get"))
    ]


def _view_class(request: HttpRequest) -> type[View] | None:
    """The class-based view an /_allauth/ path resolves to, or None."""
    if not request.path_info.startswith(ALLAUTH_PREFIX):
        return None
    try:
        match = resolve(request.path_info)
    except Resolver404:
        return None
    # as_view() sets view_class, and the decorators allauth wraps it in copy it
    # (functools.wraps). A function view keeps its own checks.
    return getattr(match.func, "view_class", None)


class AllauthMethodMiddleware:
    """405, OPTIONS and HEAD of the views under /_allauth/, before allauth runs."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponseBase]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponseBase:
        view_class = _view_class(request)
        if view_class is None:
            return self.get_response(request)
        allowed = allowed_methods(view_class)
        if request.method not in allowed or request.method == "OPTIONS":
            return self._without_the_view(request, ", ".join(allowed))
        if request.method == "HEAD":
            return self._head_as_get(request)
        return self.get_response(request)

    def _without_the_view(self, request: HttpRequest, allow: str) -> HttpResponse:
        if request.method == "OPTIONS":
            # As Django's View.options(): 200, Allow, no body. ApiCommonMiddleware
            # adds Content-Length: 0.
            response = HttpResponse()
        else:
            response = json_error(
                METHOD_NOT_ALLOWED_CODE,
                METHOD_NOT_ALLOWED_DETAIL,
                HTTPStatus.METHOD_NOT_ALLOWED,
            )
        response["Allow"] = allow
        return response

    def _head_as_get(self, request: HttpRequest) -> HttpResponseBase:
        # allauth treats every method but GET as one with a body: a HEAD ran the
        # route's input, and account/phone answered 500. Run the GET instead, as
        # ApiContractMiddleware does under /api/v1/; the server drops the body.
        request.method = "GET"
        try:
            return self.get_response(request)
        finally:
            request.method = "HEAD"
