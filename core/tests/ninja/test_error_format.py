"""What the API answers to each kind of exception (core/api/exceptions.py)."""

from http import HTTPStatus

import pytest
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db import transaction
from django.db.models import ProtectedError
from django.db.models import RestrictedError
from django.db.models import Value
from django.http import Http404
from django.http import HttpRequest
from ninja.errors import HttpError
from ninja.pagination import CursorPagination
from ninja.pagination import paginate

from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.api.schemas import InputSchema
from core.exceptions import ApplicationError
from core.tests.ninja.support import client_for

DUPLICATE = {
    "code": "already_exists",
    "detail": "That value is already in use.",
}
PROTECTED = {
    "code": "protected",
    "detail": "This resource has dependent records and cannot be deleted.",
}


@pytest.mark.parametrize(
    ("raised", "status", "body"),
    [
        (
            ApplicationError("Taken.", code="taken", extra={"field": "sku"}),
            HTTPStatus.CONFLICT,
            {"code": "taken", "detail": "Taken.", "extra": {"field": "sku"}},
        ),
        (
            ApplicationError("No.", code="no", status_code=HTTPStatus.FORBIDDEN),
            HTTPStatus.FORBIDDEN,
            {"code": "no", "detail": "No."},
        ),
        (ProtectedError("x", set()), HTTPStatus.CONFLICT, PROTECTED),
        (RestrictedError("x", set()), HTTPStatus.CONFLICT, PROTECTED),
        (
            PermissionDenied("Only the owner."),
            HTTPStatus.FORBIDDEN,
            {"code": "permission_denied", "detail": "Only the owner."},
        ),
        (
            PermissionDenied(),
            HTTPStatus.FORBIDDEN,
            {"code": "permission_denied", "detail": "Forbidden"},
        ),
        (
            # The message names the model, so the client never sees it.
            Http404("No User matches the given query."),
            HTTPStatus.NOT_FOUND,
            {"code": "not_found", "detail": "Not Found"},
        ),
        (
            HttpError(HTTPStatus.BAD_REQUEST, "Too wide."),
            HTTPStatus.BAD_REQUEST,
            {"code": "bad_request", "detail": "Too wide."},
        ),
        (
            HttpError(HTTPStatus.UNAUTHORIZED, "Who?"),
            HTTPStatus.UNAUTHORIZED,
            {"code": "not_authenticated", "detail": "Who?"},
        ),
        (
            ValidationError({"name": ["Bad."], "__all__": ["Bad pair."]}),
            HTTPStatus.UNPROCESSABLE_ENTITY,
            {
                "code": "validation_error",
                "detail": "Invalid input.",
                "errors": [
                    {"type": "invalid", "loc": ["name"], "msg": "Bad."},
                    {"type": "invalid", "loc": [], "msg": "Bad pair."},
                ],
            },
        ),
        (
            ValidationError({"number": ValidationError("Taken.", code="unique")}),
            HTTPStatus.CONFLICT,
            DUPLICATE,
        ),
        (
            ValidationError("Taken.", code="unique_together"),
            HTTPStatus.CONFLICT,
            DUPLICATE,
        ),
        (
            # violation_error_code of a constraint with its own message.
            ValidationError("That room is booked.", code="already_exists"),
            HTTPStatus.CONFLICT,
            DUPLICATE,
        ),
        (
            # Two problems: the client gets the list.
            ValidationError(
                [
                    ValidationError("Taken.", code="unique"),
                    ValidationError("Bad.", code="rule"),
                ]
            ),
            HTTPStatus.UNPROCESSABLE_ENTITY,
            {
                "code": "validation_error",
                "detail": "Invalid input.",
                "errors": [
                    {"type": "unique", "loc": [], "msg": "Taken."},
                    {"type": "rule", "loc": [], "msg": "Bad."},
                ],
            },
        ),
        (
            ValidationError("Bad.", code="rule"),
            HTTPStatus.UNPROCESSABLE_ENTITY,
            {
                "code": "validation_error",
                "detail": "Invalid input.",
                "errors": [{"type": "rule", "loc": [], "msg": "Bad."}],
            },
        ),
        (
            # As full_clean() raises them: the message still needs its params.
            ValidationError("Over %(limit)d.", code="max_value", params={"limit": 3}),
            HTTPStatus.UNPROCESSABLE_ENTITY,
            {
                "code": "validation_error",
                "detail": "Invalid input.",
                "errors": [{"type": "max_value", "loc": [], "msg": "Over 3."}],
            },
        ),
    ],
    ids=[
        "application-error",
        "application-error-403",
        "protected",
        "restricted",
        "permission-denied",
        "permission-denied-without-message",
        "http404",
        "http-error",
        "http-error-401",
        "validation-by-field",
        "duplicate-field",
        "duplicate-fields-together",
        "duplicate-by-its-own-code",
        "duplicate-and-another",
        "validation",
        "validation-with-params",
    ],
)
def test_an_exception_answers_its_status_and_body(
    raised: Exception, status: HTTPStatus, body: dict[str, object]
) -> None:
    def view(request: HttpRequest) -> None:
        raise raised

    response = client_for(view).get("/")

    assert response.status_code == status
    assert response.json() == body
    assert response.has_header("WWW-Authenticate") == (
        status == HTTPStatus.UNAUTHORIZED
    )


@pytest.mark.django_db
def test_a_duplicate_only_the_database_sees_is_a_conflict() -> None:
    # What the loser of a race gets: its full_clean() ran before the other's insert.
    def view(request: HttpRequest) -> None:
        with transaction.atomic():
            User.objects.bulk_create(
                [User(email="a@x.invalid"), User(email="A@x.invalid")]
            )

    response = client_for(view).post("/")

    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == DUPLICATE


@pytest.mark.django_db
def test_any_other_broken_constraint_is_a_bug() -> None:
    def view(request: HttpRequest) -> None:
        with transaction.atomic():
            User.objects.filter(pk=UserFactory.create().pk).update(email=Value(None))

    with pytest.raises(IntegrityError):
        client_for(view).post("/")


class _ItemIn(InputSchema):
    size: int


class _OrderIn(InputSchema):
    items: list[_ItemIn]


def test_a_validation_error_is_ninjas_own_list() -> None:
    def view(request: HttpRequest, body: _OrderIn) -> None:
        return None

    response = client_for(view).post("/", json={"items": [{"size": "x"}], "typo": 1})

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    errors = response.json()["errors"]
    assert [(error["type"], error["loc"]) for error in errors] == [
        ("int_parsing", ["body", "body", "items", 0, "size"]),
        ("extra_forbidden", ["body", "body", "typo"]),
    ]


def test_a_tampered_cursor_is_a_validation_error() -> None:
    # Ninja's CursorPagination raises an error without type, loc or msg.
    @paginate(CursorPagination)
    def view(request: HttpRequest) -> list[int]:
        return []

    response = client_for(view, response=list[int]).get("/?cursor=!!")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert response.json()["errors"] == [
        {"type": "invalid", "loc": ["query", "cursor"], "msg": "Invalid Cursor"}
    ]
