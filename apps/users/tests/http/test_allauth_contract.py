"""
allauth's headless contract as the template ships it (docs/api.md, Out of scope).

These pin allauth's behaviour, not the template's: if an upgrade changes one,
docs/api.md and the clients must change with it.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

import pytest
from django.test import Client
from django.test import override_settings

from core.tests.accounts import verified_user
from core.tests.routes import _routes
from core.tests.routes import root_urlpatterns

pytestmark = pytest.mark.django_db

LOGIN_URL = "/_allauth/app/v1/auth/login"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESEND_URL = "/_allauth/app/v1/auth/email/verify/resend"
SESSION_URL = "/_allauth/app/v1/auth/session"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", LOGIN_URL),
        ("get", SESSION_URL),
        ("post", RESET_REQUEST_URL),
    ],
)
def test_allauth_path_with_a_trailing_slash_is_json_404_not_a_redirect(
    client: Client,
    method: str,
    path: str,
) -> None:
    response = getattr(client, method)(f"{path}/", {}, content_type="application/json")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert "Location" not in response.headers
    assert response.headers["Content-Type"].startswith("application/json")
    assert response.json()["code"] == "not_found"


@override_settings(DEBUG=True)
def test_allauth_login_with_slash_is_404_under_debug(client: Client) -> None:
    response = client.post(f"{LOGIN_URL}/", {}, content_type="application/json")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert "Location" not in response.headers


def test_allauth_login_without_slash_is_not_404(client: Client) -> None:
    response = client.post(
        LOGIN_URL,
        {"email": "nobody@example.com", "password": "x"},
        content_type="application/json",
    )

    assert response.status_code != HTTPStatus.NOT_FOUND
    assert response.status_code == HTTPStatus.BAD_REQUEST


def test_login_lockout_is_400_too_many_login_attempts_without_retry_after(
    settings: Any,
    client: Client,
) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"login_failed": "2/m/key"}
    user = verified_user("lock@example.com")

    responses = [
        client.post(
            LOGIN_URL,
            {"email": user.email, "password": "Wrong-P@ssw0rd!"},
            content_type="application/json",
        )
        for _ in range(3)
    ]

    assert responses[0].status_code == HTTPStatus.BAD_REQUEST
    assert responses[0].json()["errors"][0]["code"] == "email_password_mismatch"
    limited = responses[2]
    assert limited.status_code == HTTPStatus.BAD_REQUEST
    assert limited.json()["status"] == HTTPStatus.BAD_REQUEST
    assert limited.json()["errors"][0]["code"] == "too_many_login_attempts"
    assert "Retry-After" not in limited.headers


def test_no_allauth_route_answers_500_to_an_anonymous_request() -> None:
    client = Client(raise_request_exception=False)
    routes = [
        route
        for route in _routes(root_urlpatterns())
        if route.startswith("_allauth/") and "<" not in route
    ]
    methods = ("get", "post", "put", "patch", "delete", "options", "head", "trace")

    errors = [
        f"{method.upper()} /{route}"
        for route in routes
        for method in methods
        if getattr(client, method)(f"/{route}").status_code
        >= HTTPStatus.INTERNAL_SERVER_ERROR
    ]

    assert routes
    assert errors == []
