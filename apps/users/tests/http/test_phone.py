"""allauth's phone routes are mounted but phone support is off: none is a 500."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.test import Client

from core.tests.accounts import session_token

if TYPE_CHECKING:
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

BASE = "/_allauth/app/v1"
PHONE = "+525512345678"


def _token() -> str:
    return session_token("phone@example.com")


def _call(method: str, route: str, token: str | None = None) -> ClientResponse:
    headers = {"HTTP_X_SESSION_TOKEN": token} if token else {}
    return getattr(Client(), method)(
        f"{BASE}{route}",
        {"phone": PHONE, "code": "123456"},
        content_type="application/json",
        **headers,
    )


def test_adding_a_phone_is_refused_with_400() -> None:
    response = _call("post", "/account/phone", _token())

    assert response.status_code == HTTPStatus.BAD_REQUEST
    # The message sends whoever reads the error to the doc that turns phones on.
    assert response.json()["errors"] == [
        {
            "message": "Phone numbers are not enabled in this template; "
            "see docs/auth/phone.md.",
            "code": "phone_not_supported",
            "param": "phone",
        }
    ]


def test_a_user_has_no_phone() -> None:
    response = _call("get", "/account/phone", _token())

    assert response.status_code == HTTPStatus.OK
    assert response.json()["data"] == []


@pytest.mark.parametrize(
    ("route", "authenticated"),
    [("/auth/phone/verify", False)],
)
def test_verification_without_a_pending_flow_is_409(
    route: str,
    *,
    authenticated: bool,
) -> None:
    response = _call("post", route, _token() if authenticated else None)

    assert response.status_code == HTTPStatus.CONFLICT


@pytest.mark.parametrize(
    ("method", "expected"),
    [("get", HTTPStatus.UNAUTHORIZED)],
)
def test_anonymous_phone_management(method: str, expected: HTTPStatus) -> None:
    response = _call(method, "/account/phone")

    assert response.status_code == expected
