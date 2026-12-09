"""A cross-origin browser client can read the contract's response headers.

Cross-origin, a browser shows JavaScript only the CORS-safelisted response
headers and those in Access-Control-Expose-Headers. The contract sends
Location on a 201 and Retry-After on a 429, and every response carries the
request id that the logs show.
"""

from __future__ import annotations

from contextlib import closing
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.http import HttpResponse
from django.test import RequestFactory
from django.utils.module_loading import import_string

from core.middleware import REQUEST_ID_HEADER

if TYPE_CHECKING:
    from pathlib import Path

    from django.test import Client
    from pytest_django.fixtures import Settings

ORIGIN = "https://frontend.example.com"


@pytest.mark.django_db
def test_a_browser_client_may_read_the_contract_headers(
    user_client: Client, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    response = user_client.get("/api/v1/users/me/", headers={"Origin": ORIGIN})
    assert response.status_code == HTTPStatus.OK
    assert response["Access-Control-Allow-Origin"] == ORIGIN
    exposed = response["Access-Control-Expose-Headers"].lower().split(", ")
    assert sorted(exposed) == ["location", "retry-after", "x-request-id"]


@pytest.mark.django_db
def test_a_browser_client_may_read_the_request_id(
    user_client: Client, settings: Settings
) -> None:
    # The name the middleware sends is the one exposed, whatever its case.
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    response = user_client.get("/api/v1/users/me/", headers={"Origin": ORIGIN})
    exposed = response["Access-Control-Expose-Headers"].lower().split(", ")
    assert REQUEST_ID_HEADER in response
    assert REQUEST_ID_HEADER.lower() in exposed


# The allauth headless headers a browser client sends cross-origin.
CLIENT_HEADERS = ["x-session-token", "x-email-verification-key", "x-password-reset-key"]


@pytest.mark.django_db
def test_a_browser_client_may_send_the_headless_headers(
    client: Client, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    response = client.options(
        "/api/v1/users/me/",
        headers={
            "Origin": ORIGIN,
            "Access-Control-Request-Method": "PATCH",
            "Access-Control-Request-Headers": ", ".join(CLIENT_HEADERS),
        },
    )
    assert response["Access-Control-Allow-Origin"] == ORIGIN
    allowed = response["Access-Control-Allow-Headers"].lower().split(", ")
    assert set(CLIENT_HEADERS) <= set(allowed)


@pytest.mark.django_db
def test_an_unknown_origin_gets_no_cors_headers(user_client: Client) -> None:
    # The negative case: without an allowed origin nothing is exposed.
    response = user_client.get("/api/v1/users/me/", headers={"Origin": ORIGIN})
    assert response.status_code == HTTPStatus.OK
    assert "Access-Control-Expose-Headers" not in response


@pytest.mark.django_db
def test_static_files_are_not_readable_from_any_origin(
    settings: Settings, tmp_path: Path
) -> None:
    # WhiteNoise's default would answer Access-Control-Allow-Origin: *. It reads
    # STATIC_ROOT and its settings when it is built, so build one over a folder
    # (WhiteNoise ships no type information, hence import_string).
    (tmp_path / "app.css").write_text("body {}")
    settings.STATIC_ROOT = str(tmp_path)
    whitenoise = import_string("whitenoise.middleware.WhiteNoiseMiddleware")
    middleware = whitenoise(lambda _request: HttpResponse(status=404))

    response = middleware(
        RequestFactory().get(
            "/static/app.css", headers={"Origin": "https://other.example.com"}
        )
    )

    with closing(response):
        assert response.status_code == HTTPStatus.OK
        assert "Access-Control-Allow-Origin" not in response.headers
