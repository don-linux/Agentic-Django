from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from django.test import Client

ME_URL = "/api/v1/users/me/"


@pytest.mark.django_db
@pytest.mark.parametrize("headers", [{}, {"X-Session-Token": ""}])
def test_unauthenticated_is_401_with_its_header(
    client: Client, headers: dict[str, str]
) -> None:
    response = client.get(ME_URL, headers=headers)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response["WWW-Authenticate"] == "X-Session-Token"
    assert response.json() == {"code": "not_authenticated", "detail": "Unauthorized"}


@pytest.mark.django_db
def test_a_malformed_body_is_400(user_client: Client) -> None:
    response = user_client.patch(ME_URL, "{not json", content_type="application/json")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json() == {
        "code": "bad_request",
        "detail": "Cannot parse request body",
    }
