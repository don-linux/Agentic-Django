"""A cross-origin browser client can read the contract's response headers.

Cross-origin, a browser shows JavaScript only the CORS-safelisted response
headers and those in Access-Control-Expose-Headers: Retry-After on a 429, and
the request id that the logs show.
"""

from __future__ import annotations

from contextlib import closing
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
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
    # Or the browser would neither send the session cookie nor show the answer.
    assert response["Access-Control-Allow-Credentials"] == "true"
    exposed = response["Access-Control-Expose-Headers"].lower().split(", ")
    assert sorted(exposed) == ["retry-after", "x-request-id"]


# The allauth headless headers a browser client sends cross-origin.
CLIENT_HEADERS = [
    "x-csrftoken",
    "x-session-token",
    "x-email-verification-key",
    "x-password-reset-key",
]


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
    # The negative case: without an allowed origin the browser is told nothing.
    response = user_client.get("/api/v1/users/me/", headers={"Origin": ORIGIN})
    assert response.status_code == HTTPStatus.OK
    sent = [name.lower() for name in response.headers]
    assert [name for name in sent if name.startswith("access-control-")] == []


@pytest.mark.django_db
def test_static_files_are_served_but_not_readable_from_any_origin(
    settings: Settings, client: Client
) -> None:
    # WhiteNoise's default would answer Access-Control-Allow-Origin: *. The tests
    # run without collectstatic, so WhiteNoise finds the admin's files in the apps.
    settings.WHITENOISE_USE_FINDERS = True

    response = client.get(
        "/static/admin/css/base.css", headers={"Origin": "https://other.example.com"}
    )

    with closing(response):
        assert response.status_code == HTTPStatus.OK
        assert "Access-Control-Allow-Origin" not in response.headers
