from __future__ import annotations

from http import HTTPStatus

import pytest
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError
from django.db.models import RestrictedError
from django.http import Http404
from ninja import Router
from ninja.errors import Throttled
from ninja.testing import TestClient

from apps.users.models import User
from core.exceptions import ApplicationError
from core.exceptions import ConflictError
from core.tests.ninja.support import make_api


def _client(raises):
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.api_operation(["GET", "POST"], "/err/", auth=None)
    def err(request):
        raises()
        return {"ok": True}

    api.add_router("/", router)
    return TestClient(api)


def test_application_error_maps_to_its_status_and_code() -> None:
    def raises() -> None:
        msg = "Gone."
        raise ApplicationError(msg, code="gone", status_code=HTTPStatus.GONE)

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.GONE
    assert response.json() == {"code": "gone", "detail": "Gone."}


def test_conflict_error_defaults_to_409_and_includes_extra() -> None:
    def raises() -> None:
        msg = "Taken."
        raise ConflictError(msg, code="taken", extra={"field": "email"})

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.CONFLICT
    body = response.json()
    assert body["code"] == "taken"
    assert body["detail"] == "Taken."
    assert body.get("extra") == {"field": "email"}


def _raise_protected() -> None:
    msg = "Cannot delete."
    raise ProtectedError(msg, set())


def _raise_restricted() -> None:
    msg = "Cannot delete."
    raise RestrictedError(msg, set())


@pytest.mark.parametrize("raises", [_raise_protected, _raise_restricted])
def test_protected_and_restricted_errors_map_to_409(raises) -> None:
    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.CONFLICT
    assert response.json() == {
        "code": "protected",
        "detail": "This resource has dependent records and cannot be deleted.",
    }


def test_django_permission_denied_maps_to_permission_denied() -> None:
    def raises() -> None:
        raise PermissionDenied

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json()["code"] == "permission_denied"


def test_django_permission_denied_keeps_its_message() -> None:
    def raises() -> None:
        msg = "Only the owner can do this."
        raise PermissionDenied(msg)

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json() == {
        "code": "permission_denied",
        "detail": "Only the owner can do this.",
    }


def test_django_permission_denied_without_a_message_has_the_default_detail() -> None:
    def raises() -> None:
        raise PermissionDenied

    response = _client(raises).get("/err/")
    assert response.json() == {
        "code": "permission_denied",
        "detail": "Forbidden",
    }


def test_throttled_keeps_retry_after_header() -> None:
    wait = 7

    def raises() -> None:
        raise Throttled(wait=wait)

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json()["code"] == "throttled"
    assert int(response.headers["Retry-After"]) == wait


def test_throttled_without_a_wait_has_no_retry_after() -> None:
    def raises() -> None:
        raise Throttled(wait=None)

    response = _client(raises).get("/err/")
    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json() == {"code": "throttled", "detail": "Too many requests."}
    assert not response.has_header("Retry-After")


def test_django_dict_validation_error_maps_to_400_json() -> None:
    def raises() -> None:
        raise DjangoValidationError(
            {"name": ["Invalid name."], "__all__": ["Cross-field rule failed."]}
        )

    response = _client(raises).post("/err/", json={})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        "code": "validation_error",
        "detail": "Invalid input.",
        "fields": {
            "name": [{"code": "invalid", "detail": "Invalid name."}],
            "non_field_errors": [
                {"code": "invalid", "detail": "Cross-field rule failed."}
            ],
        },
    }


def test_django_plain_validation_error_maps_to_non_field_errors() -> None:
    def raises() -> None:
        msg = "Service rule violated."
        raise DjangoValidationError(msg)

    response = _client(raises).post("/err/", json={})
    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        "code": "validation_error",
        "detail": "Invalid input.",
        "fields": {
            "non_field_errors": [
                {"code": "invalid", "detail": "Service rule violated."}
            ]
        },
    }


def test_object_does_not_exist_maps_to_404_json() -> None:
    def raises() -> None:
        msg = "User matching query does not exist."
        raise User.DoesNotExist(msg)

    # Ninja does not catch Model.DoesNotExist; core.api.exceptions maps it, and
    # Http404, to 404. A 404 never repeats the exception's message, which may
    # name a model.
    def raises_404() -> None:
        msg = "No User matches the given query."
        raise Http404(msg)

    for raiser in (raises, raises_404):
        response = _client(raiser).get("/err/")
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert response.json() == {"code": "not_found", "detail": "Not Found"}
