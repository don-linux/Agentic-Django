"""The error body built without any API framework (core/errors.py)."""

from __future__ import annotations

from http import HTTPStatus

import pytest

from core.errors import status_error_body


@pytest.mark.parametrize(
    ("status", "code", "detail"),
    [
        (HTTPStatus.BAD_REQUEST, "bad_request", "Bad Request"),
        (HTTPStatus.UNAUTHORIZED, "not_authenticated", "Unauthorized"),
        (HTTPStatus.FORBIDDEN, "permission_denied", "Forbidden"),
        (HTTPStatus.NOT_FOUND, "not_found", "Not Found"),
        (HTTPStatus.METHOD_NOT_ALLOWED, "method_not_allowed", "Method Not Allowed"),
        (HTTPStatus.TOO_MANY_REQUESTS, "throttled", "Too Many Requests"),
        (HTTPStatus.INTERNAL_SERVER_ERROR, "server_error", "Internal Server Error"),
    ],
)
def test_the_status_names_the_code(status: int, code: str, detail: str) -> None:
    assert status_error_body(status) == {"code": code, "detail": detail}
