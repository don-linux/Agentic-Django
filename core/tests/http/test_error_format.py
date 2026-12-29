from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

ME_URL = "/api/v1/users/me/"


@pytest.mark.django_db
@pytest.mark.parametrize("headers", [{}, {"X-Session-Token": ""}])
def test_unauthenticated_is_401_with_its_header(
    client: Client, headers: dict[str, str]
) -> None:
    response = client.get(ME_URL, headers=headers)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response["WWW-Authenticate"] == "X-Session-Token, Bearer"
    assert response.json() == {"code": "not_authenticated", "detail": "Unauthorized"}


@pytest.mark.django_db
def test_a_malformed_body_is_400(user_client: Client) -> None:
    response = user_client.patch(ME_URL, "{not json", content_type="application/json")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        "code": "bad_request",
        "detail": "Cannot parse request body",
    }


@pytest.mark.django_db
def test_a_body_over_the_size_limit_is_400(
    user_client: Client, settings: Settings
) -> None:
    # Valid JSON, so only its size can refuse it: read whole, the name would be 422.
    body = {"name": "x" * settings.DATA_UPLOAD_MAX_MEMORY_SIZE}

    response = user_client.patch(ME_URL, body, content_type="application/json")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "bad_request"


@pytest.mark.django_db
@pytest.mark.usefixtures("throttled_api")
def test_users_me_returns_429_with_retry_after(user_client: Client) -> None:
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK
    response = user_client.get(ME_URL)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json()["code"] == "throttled"
    assert int(response.headers["Retry-After"]) > 0
