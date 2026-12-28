"""
The API's error body, {"code", "detail"}, and Django's error views that answer with it.

The API's exception handlers (core.api.exceptions) and the views below build it
here, so a request that never reaches an API view gets the same body. Domain
code: it never imports the API layer. See docs/api.md#errors.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.http import JsonResponse

if TYPE_CHECKING:
    from collections.abc import Sequence

    from django.http import HttpRequest

# The code of a status is its name in lower case (404 is not_found), except these.
_STATUS_CODES: dict[int, str] = {
    HTTPStatus.UNAUTHORIZED: "not_authenticated",
    HTTPStatus.FORBIDDEN: "permission_denied",
    HTTPStatus.TOO_MANY_REQUESTS: "throttled",
    HTTPStatus.INTERNAL_SERVER_ERROR: "server_error",
}


def error_body(
    code: str, detail: str, *, extra: dict[str, object] | None = None
) -> dict[str, object]:
    body: dict[str, object] = {"code": code, "detail": detail}
    if extra is not None:
        body["extra"] = extra
    return body


def status_error_body(status: int, detail: str = "") -> dict[str, object]:
    """The body of an error that has no code of its own: the status names it."""
    known = HTTPStatus(status)
    return error_body(
        _STATUS_CODES.get(status, known.name.lower()), detail or known.phrase
    )


def validation_error_body(errors: Sequence[dict[str, object]]) -> dict[str, object]:
    return {**error_body("validation_error", "Invalid input."), "errors": errors}


def json_error(status: int) -> JsonResponse:
    """An error answered outside Ninja. It never says why: that may be internal."""
    return JsonResponse(status_error_body(status), status=status)


# handler400, handler403, handler404 and handler500 (config/urls.py).


def bad_request(request: HttpRequest, exception: Exception) -> JsonResponse:
    return json_error(HTTPStatus.BAD_REQUEST)


def permission_denied(request: HttpRequest, exception: Exception) -> JsonResponse:
    return json_error(HTTPStatus.FORBIDDEN)


def page_not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return json_error(HTTPStatus.NOT_FOUND)


def server_error(request: HttpRequest) -> JsonResponse:
    return json_error(HTTPStatus.INTERNAL_SERVER_ERROR)
