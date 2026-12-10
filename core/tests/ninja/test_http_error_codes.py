"""An HttpError answers the registered code of its status (docs/api.md#error-codes).

A status with one registered code gets it, and the detail is the HttpError's
message. 409 has several codes (protected, already_exists,
idempotency_key_reused), so it keeps "error", like a status with none.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.http import HttpRequest
from ninja import Router
from ninja.errors import AuthenticationError
from ninja.errors import AuthorizationError
from ninja.errors import HttpError
from ninja.testing import TestClient

from core.tests.ninja.support import make_api


def _client(exc: HttpError) -> TestClient:
    api = make_api(throttle=[], auth=None)
    router = Router()

    @router.get("/err/", auth=None)
    def err(request: HttpRequest) -> None:
        raise exc

    api.add_router("/", router)
    return TestClient(api)


# (status, message) -> the code it answers, with the message as the detail.
TABLE = {
    # Ninja's own raise sites and messages.
    (HTTPStatus.BAD_REQUEST, "Cannot parse request body"): "parse_error",
    (HTTPStatus.FORBIDDEN, "CSRF check Failed"): "permission_denied",
    # Any message: the code follows the status alone.
    (HTTPStatus.BAD_REQUEST, "nope"): "parse_error",
    (HTTPStatus.FORBIDDEN, "nope"): "permission_denied",
    (HTTPStatus.NOT_FOUND, "nope"): "not_found",
    (HTTPStatus.METHOD_NOT_ALLOWED, "nope"): "method_not_allowed",
    (HTTPStatus.NOT_ACCEPTABLE, "nope"): "not_acceptable",
    (HTTPStatus.GONE, "nope"): "gone",
    (HTTPStatus.PRECONDITION_FAILED, "nope"): "precondition_failed",
    (HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "nope"): "unsupported_media_type",
    (HTTPStatus.TOO_MANY_REQUESTS, "nope"): "throttled",
}


def _answer(status: HTTPStatus, message: str) -> tuple[int, object]:
    response = _client(HttpError(status, message)).get("/err/")
    return response.status_code, response.json()


def test_an_http_error_answers_the_code_of_its_status() -> None:
    # One equality: a broken row shows up in the dict diff with its key.
    answers = {(status, message): _answer(status, message) for status, message in TABLE}

    assert answers == {
        (status, message): (status, {"code": code, "detail": message})
        for (status, message), code in TABLE.items()
    }


@pytest.mark.parametrize("status", [HTTPStatus.CONFLICT, HTTPStatus.IM_A_TEAPOT])
def test_a_status_without_one_registered_code_answers_error(status: HTTPStatus) -> None:
    response = _client(HttpError(status, "nope")).get("/err/")

    assert response.status_code == status
    assert response.json() == {"code": "error", "detail": "nope"}


def test_a_401_http_error_asks_for_the_session_token() -> None:
    response = _client(HttpError(HTTPStatus.UNAUTHORIZED, "nope")).get("/err/")

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.headers.get("WWW-Authenticate") == "X-Session-Token"
    assert response.json() == {"code": "not_authenticated", "detail": "nope"}


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (AuthorizationError(message="nope"), HTTPStatus.FORBIDDEN, "permission_denied"),
        (
            AuthenticationError(message="nope"),
            HTTPStatus.UNAUTHORIZED,
            "not_authenticated",
        ),
    ],
)
def test_ninja_s_auth_errors_answer_their_own_code(
    exc: HttpError, status: HTTPStatus, code: str
) -> None:
    response = _client(exc).get("/err/")

    assert response.status_code == status
    assert response.json() == {"code": code, "detail": "nope"}
