"""
allauth's headless contract as the template ships it (docs/api.md, Out of scope).

These pin allauth's behaviour, not the template's: if an upgrade changes one,
docs/api.md and the clients must change with it.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.test import Client

from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.routes import all_routes
from core.tests.routes import root_urlpatterns

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db


def test_login_lockout_is_400_too_many_login_attempts_without_retry_after(
    settings: Settings,
) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"login_failed": "2/m/key"}
    user = verified_user("lock@example.com")

    responses = [post_login(user.email, "Wrong-P@ssw0rd!") for _ in range(3)]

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
        for route in all_routes(root_urlpatterns())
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
