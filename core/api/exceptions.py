"""The API's error bodies: {code, detail}, with errors on a validation failure.

https://django-ninja.dev/guide/errors/ and docs/api.md#errors.
"""

import logging
from http import HTTPStatus
from typing import TYPE_CHECKING

from django.core.exceptions import NON_FIELD_ERRORS
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError
from django.db.models import RestrictedError
from django.http import Http404
from ninja.errors import HttpError
from ninja.errors import ValidationError
from psycopg.errors import ExclusionViolation
from psycopg.errors import UniqueViolation

from core import errors
from core.exceptions import ApplicationError

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django.http import HttpResponse
    from ninja import NinjaAPI

logger = logging.getLogger(__name__)

# full_clean()'s codes for a value that another row has:
# https://docs.djangoproject.com/en/stable/ref/models/constraints/#violation-error-code
_DUPLICATE_CODES = {"unique", "unique_together", "already_exists"}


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
    @api.exception_handler(HttpError)
    def on_http_error(request: HttpRequest, exc: HttpError) -> HttpResponse:
        response = api.create_response(
            request,
            errors.status_error_body(exc.status_code, str(exc)),
            status=exc.status_code,
        )
        if exc.status_code == HTTPStatus.UNAUTHORIZED:
            # Some HTTP clients, Android's among them, fail on a 401 without it.
            response["WWW-Authenticate"] = "X-Session-Token"
        return response

    @api.exception_handler(ValidationError)
    def on_ninja_validation(request: HttpRequest, exc: ValidationError) -> HttpResponse:
        return api.create_response(
            request,
            errors.validation_error_body(_ninja_errors(exc)),
            status=HTTPStatus.UNPROCESSABLE_ENTITY,
        )

    @api.exception_handler(Http404)
    def on_not_found(request: HttpRequest, exc: Http404) -> HttpResponse:
        # Never the exception's message: get_object_or_404 names the model in it.
        return api.create_response(
            request,
            errors.status_error_body(HTTPStatus.NOT_FOUND),
            status=HTTPStatus.NOT_FOUND,
        )

    @api.exception_handler(PermissionDenied)
    def on_permission_denied(
        request: HttpRequest, exc: PermissionDenied
    ) -> HttpResponse:
        return api.create_response(
            request,
            errors.status_error_body(HTTPStatus.FORBIDDEN, str(exc)),
            status=HTTPStatus.FORBIDDEN,
        )

    _register_domain_handlers(api)


def _register_domain_handlers(api: NinjaAPI) -> None:
    """What services and models raise."""

    def conflict(request: HttpRequest, code: str, detail: str) -> HttpResponse:
        return api.create_response(
            request, errors.error_body(code, detail), status=HTTPStatus.CONFLICT
        )

    def duplicate(request: HttpRequest) -> HttpResponse:
        return conflict(request, "already_exists", "That value is already in use.")

    @api.exception_handler(ApplicationError)
    def on_application_error(
        request: HttpRequest, exc: ApplicationError
    ) -> HttpResponse:
        return api.create_response(
            request,
            errors.error_body(exc.code, exc.message, extra=exc.extra),
            status=exc.status_code,
        )

    @api.exception_handler(DjangoValidationError)
    def on_django_validation(
        request: HttpRequest, exc: DjangoValidationError
    ) -> HttpResponse:
        found = _django_errors(exc)
        if found and all(error["type"] in _DUPLICATE_CODES for error in found):
            return duplicate(request)
        return api.create_response(
            request,
            errors.validation_error_body(found),
            status=HTTPStatus.UNPROCESSABLE_ENTITY,
        )

    @api.exception_handler(IntegrityError)
    def on_integrity_error(request: HttpRequest, exc: IntegrityError) -> HttpResponse:
        # Another request saved the same value after this one's full_clean(). Any
        # other broken constraint is a bug: a 500.
        if isinstance(exc.__cause__, UniqueViolation | ExclusionViolation):
            logger.warning("Duplicate: %s", exc.__cause__.diag.constraint_name)
            return duplicate(request)
        raise exc

    @api.exception_handler(ProtectedError)
    @api.exception_handler(RestrictedError)
    def on_protected(request: HttpRequest, exc: Exception) -> HttpResponse:
        return conflict(
            request,
            "protected",
            "This resource has dependent records and cannot be deleted.",
        )
