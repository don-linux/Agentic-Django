"""The API's error bodies: {code, detail}, with errors on a validation failure.

https://django-ninja.dev/guide/errors/ and docs/api.md#errors.
"""

from http import HTTPStatus
from typing import TYPE_CHECKING

from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError
from django.db.models import RestrictedError
from django.http import Http404
from ninja.errors import HttpError
from ninja.errors import ValidationError

from core import errors
from core.exceptions import ApplicationError

if TYPE_CHECKING:
    from collections.abc import Mapping

    from django.http import HttpRequest
    from django.http import HttpResponse
    from ninja import NinjaAPI


def _ninja_errors(exc: ValidationError) -> list[dict[str, object]]:
    # Ninja's own list, except that its CursorPagination raises {"cursor": message}.
    return [
        error
        if "msg" in error
        else {
            "type": "invalid",
            "loc": ["query", *error],
            "msg": " ".join(map(str, error.values())),
        }
        for error in exc.errors
    ]


def _django_errors(exc: DjangoValidationError) -> list[dict[str, object]]:
    fields: dict[str, list[DjangoValidationError]] = exc.update_error_dict({})
    return [
        {
            "type": error.code or "invalid",
            "loc": [] if field == NON_FIELD_ERRORS else [field],
            "msg": error.messages[0],
        }
        for field, field_errors in fields.items()
        for error in field_errors
    ]


def register_exception_handlers(api: NinjaAPI) -> None:
    def respond(
        request: HttpRequest, status: int, body: Mapping[str, object]
    ) -> HttpResponse:
        return api.create_response(request, body, status=status)

    @api.exception_handler(HttpError)
    def on_http_error(request: HttpRequest, exc: HttpError) -> HttpResponse:
        response = respond(
            request,
            exc.status_code,
            errors.status_error_body(exc.status_code, str(exc)),
        )
        if exc.status_code == HTTPStatus.UNAUTHORIZED:
            # Some HTTP clients, Android's among them, fail on a 401 without it.
            response["WWW-Authenticate"] = "X-Session-Token"
        return response

    @api.exception_handler(ValidationError)
    def on_ninja_validation(request: HttpRequest, exc: ValidationError) -> HttpResponse:
        return respond(
            request,
            HTTPStatus.UNPROCESSABLE_ENTITY,
            errors.validation_error_body(_ninja_errors(exc)),
        )

    @api.exception_handler(DjangoValidationError)
    def on_django_validation(
        request: HttpRequest, exc: DjangoValidationError
    ) -> HttpResponse:
        return respond(
            request,
            HTTPStatus.UNPROCESSABLE_ENTITY,
            errors.validation_error_body(_django_errors(exc)),
        )

    @api.exception_handler(ApplicationError)
    def on_application_error(
        request: HttpRequest, exc: ApplicationError
    ) -> HttpResponse:
        return respond(
            request,
            exc.status_code,
            errors.error_body(exc.code, exc.message, extra=exc.extra),
        )

    @api.exception_handler(ProtectedError)
    @api.exception_handler(RestrictedError)
    def on_protected(request: HttpRequest, exc: Exception) -> HttpResponse:
        return respond(
            request,
            HTTPStatus.CONFLICT,
            errors.error_body(
                "protected",
                "This resource has dependent records and cannot be deleted.",
            ),
        )

    @api.exception_handler(Http404)
    def on_not_found(request: HttpRequest, exc: Http404) -> HttpResponse:
        # Never the exception's message: get_object_or_404 names the model in it.
        return respond(
            request,
            HTTPStatus.NOT_FOUND,
            errors.status_error_body(HTTPStatus.NOT_FOUND),
        )

    @api.exception_handler(PermissionDenied)
    def on_permission_denied(
        request: HttpRequest, exc: PermissionDenied
    ) -> HttpResponse:
        return respond(
            request,
            HTTPStatus.FORBIDDEN,
            errors.status_error_body(HTTPStatus.FORBIDDEN, str(exc)),
        )
