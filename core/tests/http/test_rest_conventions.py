from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpResponse
from django.test import Client
from django.test import override_settings
from django.urls import path
from django.views.decorators.cache import cache_control

from config import urls as project_urls
from core.tests.accounts import token_for

if TYPE_CHECKING:
    from django.http import HttpRequest

    from apps.users.models import User

pytestmark = pytest.mark.django_db


@cache_control(max_age=60, private=True)
def _cached(_request: HttpRequest) -> HttpResponse:
    return HttpResponse("{}", content_type="application/json")


# Test-only URLconf: a plain view under /api/ that chooses its own caching, in
# front of the project routes.
urlpatterns = [path("api/v1/cached/", _cached), *project_urls.urlpatterns]


@pytest.mark.parametrize("path", ["/api/v1/users/me", "/api/v1/schema"])
def test_api_path_without_trailing_slash_is_404_not_a_redirect(
    user_client: Client, path: str
) -> None:
    # A POST, the case docs/api.md#paths gives: a redirect would make most
    # clients repeat it as a GET. Every /api/ path, not only one router's.
    response = user_client.post(path, {}, content_type="application/json")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert "Location" not in response.headers
    assert response.json()["code"] == "not_found"


def test_api_root_is_not_routed(user_client: Client) -> None:
    response = user_client.get("/api/v1/")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["code"] == "not_found"


@pytest.mark.parametrize("authenticated", [True, False])
def test_api_responses_are_not_cacheable_by_default(
    client: Client,
    user: User,
    *,
    authenticated: bool,
) -> None:
    headers = {"X-Session-Token": token_for(user)} if authenticated else {}

    response = client.get("/api/v1/users/me/", headers=headers)

    cache_control = response.headers["Cache-Control"]
    assert "no-store" in cache_control
    assert "private" in cache_control


@pytest.mark.parametrize(
    ("method", "path", "status"),
    [
        # Answered by Django, not by an allauth view, so allauth's own never_cache
        # does not run: a 405 from View.dispatch and a 404 for an unrouted path.
        ("get", "/_allauth/app/v1/auth/reauthenticate", HTTPStatus.METHOD_NOT_ALLOWED),
        ("get", "/_allauth/app/v1/not-routed", HTTPStatus.NOT_FOUND),
        ("get", "/_allauth/browser/v1/config", HTTPStatus.NOT_FOUND),
        ("delete", "/api/v1/users/me/", HTTPStatus.METHOD_NOT_ALLOWED),
        ("get", "/api/v1/not-routed/", HTTPStatus.NOT_FOUND),
    ],
)
def test_error_answers_of_the_api_and_allauth_are_not_cacheable(
    user: User, method: str, path: str, status: HTTPStatus
) -> None:
    client = Client(headers={"X-Session-Token": token_for(user)})

    response = getattr(client, method)(path)

    assert response.status_code == status
    cache_control = response.headers["Cache-Control"]
    assert "no-store" in cache_control
    assert "private" in cache_control


def test_no_store_is_only_for_the_api(client: Client) -> None:
    # Outside /api/ a response keeps the caching its view chose; the JSON 404 of
    # a path that is not routed chooses none.
    response = client.get("/not-routed/")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert not response.has_header("Cache-Control")


@override_settings(ROOT_URLCONF=__name__)
def test_an_api_view_that_sets_its_own_cache_control_keeps_it(client: Client) -> None:
    response = client.get("/api/v1/cached/")

    assert response.headers["Cache-Control"] == "max-age=60, private"
