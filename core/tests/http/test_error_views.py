"""
Django's handler400/403/404/500 answer with the API's JSON error body.

See docs/api.md#errors.
"""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.test import Client
from django.test import RequestFactory
from django.test import override_settings
from django.urls import path

from config import urls as project_urls
from core.middleware import ApiJsonErrorMiddleware

if TYPE_CHECKING:
    from django.http import HttpRequest
    from pytest_django.fixtures import Settings

    from core.tests.responses import ClientResponse

INTERNAL_DETAIL = "internal state: replica db-2 unreachable"


def _boom(_request: HttpRequest) -> HttpResponse:
    raise RuntimeError(INTERNAL_DETAIL)


def _forbidden(_request: HttpRequest) -> HttpResponse:
    raise PermissionDenied


# Test-only URLconf: the project routes plus two failing plain Django views. The
# handlers are copied from config.urls, so these tests cover its settings.
urlpatterns = [
    path("boom/", _boom),
    path("forbidden/", _forbidden),
    *project_urls.urlpatterns,
]
handler400 = project_urls.handler400
handler403 = project_urls.handler403
handler404 = project_urls.handler404
handler500 = project_urls.handler500


def _assert_json_error(response: ClientResponse, status: HTTPStatus, code: str) -> None:
    assert response.status_code == status
    assert response.headers["Content-Type"] == "application/json"
    body = response.json()
    assert set(body) == {"code", "detail"}
    assert body["code"] == code


@pytest.mark.django_db
def test_unknown_route_is_json_404(
    client: Client,
) -> None:
    url = "/api/v1/does-not-exist/"

    _assert_json_error(client.get(url), HTTPStatus.NOT_FOUND, "not_found")


@override_settings(ROOT_URLCONF=__name__)
def test_unhandled_exception_is_json_500_without_exception_text() -> None:
    response = Client(raise_request_exception=False).get("/boom/")

    _assert_json_error(response, HTTPStatus.INTERNAL_SERVER_ERROR, "server_error")
    assert INTERNAL_DETAIL not in response.content.decode()


@pytest.mark.django_db
@override_settings(ROOT_URLCONF=__name__)
def test_the_django_handlers_answer_the_whole_error_body(client: Client) -> None:
    answers = {
        "400": client.get("/api/v1/users/me/", HTTP_HOST="attacker.invalid"),
        "403": client.get("/forbidden/"),
        "404": client.get("/does-not-exist/"),
    }

    assert {name: (r.status_code, r.json()) for name, r in answers.items()} == {
        "400": (
            HTTPStatus.BAD_REQUEST,
            {"code": "bad_request", "detail": "Bad Request"},
        ),
        "403": (
            HTTPStatus.FORBIDDEN,
            {"code": "permission_denied", "detail": "Forbidden"},
        ),
        "404": (
            HTTPStatus.NOT_FOUND,
            {"code": "not_found", "detail": "Not Found"},
        ),
    }


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_debug_unknown_api_routes_are_json_404(
    client: Client,
) -> None:
    url = "/_allauth/does-not-exist"

    _assert_json_error(client.get(url), HTTPStatus.NOT_FOUND, "not_found")


@pytest.mark.django_db
@override_settings(DEBUG=True)
def test_debug_technical_404_outside_the_api_stays_html(client: Client) -> None:
    response = client.get("/does-not-exist/")

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert "text/html" in response.headers["Content-Type"]


@override_settings(DEBUG=True)
@pytest.mark.parametrize(
    ("status", "code"),
    [
        (HTTPStatus.BAD_REQUEST, "bad_request"),
        (HTTPStatus.FORBIDDEN, "permission_denied"),
    ],
)
def test_debug_html_errors_on_the_api_become_json(
    rf: RequestFactory, status: HTTPStatus, code: str
) -> None:
    middleware = ApiJsonErrorMiddleware(
        lambda _request: HttpResponse("<html>debug</html>", status=status)
    )

    response = middleware(rf.get("/api/v1/users/"))

    assert isinstance(response, HttpResponse)
    assert response.status_code == status
    assert response.headers["Content-Type"] == "application/json"
    assert json.loads(response.content)["code"] == code


def test_a_json_error_is_left_alone(rf: RequestFactory) -> None:
    original = HttpResponse(
        '{"code": "x"}', status=HTTPStatus.NOT_FOUND, content_type="application/json"
    )
    middleware = ApiJsonErrorMiddleware(lambda _request: original)

    assert middleware(rf.get("/api/v1/users/")) is original


@pytest.mark.parametrize("path", ["/api/v1/no-such-route/", "/_allauth/no-such-route"])
def test_debug_json_errors_keep_the_cors_and_frame_headers(
    client: Client, settings: Settings, path: str
) -> None:
    # With DEBUG the JSON body replaces Django's HTML page; the headers that
    # CORS and X-Frame-Options set on the page must survive, or a browser
    # client on another origin sees a CORS failure instead of the error.
    settings.DEBUG = True
    settings.CORS_ALLOWED_ORIGINS = ["https://frontend.example.com"]
    response = client.get(path, headers={"Origin": "https://frontend.example.com"})
    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.headers["Content-Type"] == "application/json"
    assert (
        response.headers["Access-Control-Allow-Origin"]
        == "https://frontend.example.com"
    )
    assert response.headers["X-Frame-Options"] == "DENY"


@pytest.mark.django_db
@pytest.mark.parametrize("debug", [False, True])
def test_a_body_allauth_cannot_decode_is_the_json_bad_request(
    settings: Settings, *, debug: bool
) -> None:
    settings.DEBUG = debug

    response = Client().post(
        "/_allauth/app/v1/auth/login", "{not json", content_type="application/json"
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.headers["Content-Type"] == "application/json"
    assert response.json() == {"code": "bad_request", "detail": "Bad Request"}
