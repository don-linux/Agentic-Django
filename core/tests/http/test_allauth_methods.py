"""
The method of a /_allauth/ request is checked before allauth reads its body.

core.headless_methods.AllauthMethodMiddleware: a method the route does not take
is 405 with Allow, and OPTIONS lists the methods, without running the route's
input (docs/api.md#out-of-scope-_allauth).
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpRequest
from django.http import HttpResponse
from django.test import Client
from django.urls import path

from config.urls import urlpatterns as project_urlpatterns
from core.tests.accounts import LOGIN_URL
from core.tests.accounts import session_token
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

PHONE_URL = "/_allauth/app/v1/account/phone"
WRONG_PASSWORD = "Wrong-H0rse-Battery"
CUSTOM_URL = "/_allauth/custom/"


def _function_view(request: HttpRequest) -> HttpResponse:
    return HttpResponse(request.method)


# The project's routes plus a function view under /_allauth/, as a project may add.
urlpatterns = [path("_allauth/custom/", _function_view), *project_urlpatterns]


def _session(*, authenticated: bool) -> dict[str, str]:
    if not authenticated:
        return {}
    return {"X-Session-Token": session_token("phone@example.com")}


def _login(
    method: str, password: str, email: str = "methods@example.com"
) -> ClientResponse:
    return getattr(Client(), method)(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )


@pytest.mark.parametrize("method", ["put", "patch", "delete"])
@pytest.mark.parametrize("password", [PASSWORD, WRONG_PASSWORD])
def test_a_login_with_another_method_is_405_whatever_the_password(
    method: str, password: str
) -> None:
    verified_user("methods@example.com")

    response = _login(method, password)

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response["Allow"] == "POST, OPTIONS"
    assert response.json() == {
        "code": "method_not_allowed",
        "detail": "Method not allowed",
    }


def test_a_login_with_another_method_is_no_failed_login(settings: Settings) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"login_failed": "2/m/key"}
    verified_user("methods@example.com")

    for _ in range(3):
        _login("put", WRONG_PASSWORD)

    assert _login("post", PASSWORD).status_code == HTTPStatus.OK


def test_options_lists_the_methods_without_running_the_route(
    settings: Settings,
) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"login_failed": "2/m/key"}
    verified_user("methods@example.com")

    responses = [_login("options", WRONG_PASSWORD) for _ in range(3)]

    for response in responses:
        assert response.status_code == HTTPStatus.OK
        assert response["Allow"] == "POST, OPTIONS"
        assert response.content == b""
    assert _login("post", PASSWORD).status_code == HTTPStatus.OK


def test_the_methods_a_route_takes_still_reach_allauth() -> None:
    response = _login("post", WRONG_PASSWORD)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["errors"][0]["code"] == "email_password_mismatch"


@pytest.mark.parametrize("authenticated", [False, True])
def test_a_phone_method_allauth_does_not_handle_is_405(*, authenticated: bool) -> None:
    headers = _session(authenticated=authenticated)

    response = Client().put(
        PHONE_URL, {}, content_type="application/json", headers=headers
    )

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response["Allow"] == "GET, POST, HEAD, OPTIONS"


@pytest.mark.parametrize("authenticated", [False, True])
def test_head_answers_as_the_get(*, authenticated: bool) -> None:
    headers = _session(authenticated=authenticated)

    head = Client().head(PHONE_URL, headers=headers)
    get = Client().get(PHONE_URL, headers=headers)

    assert head.status_code == get.status_code
    assert head["Content-Type"] == get["Content-Type"]
    assert get.content
    assert head.content == b""


def test_an_unknown_allauth_path_is_still_404() -> None:
    response = Client().put("/_allauth/app/v1/auth/nothing", {})

    assert response.status_code == HTTPStatus.NOT_FOUND


@pytest.mark.urls(__name__)
def test_a_function_view_under_allauth_keeps_its_own_method_checks() -> None:
    response = Client().put(CUSTOM_URL)

    assert response.status_code == HTTPStatus.OK
    assert response.content == b"PUT"
