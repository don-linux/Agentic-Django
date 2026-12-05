from __future__ import annotations

from http import HTTPStatus
from io import BytesIO
from typing import TYPE_CHECKING
from typing import Any

import pytest

if TYPE_CHECKING:
    from django.test import Client

    from apps.users.models import User


@pytest.mark.django_db
class TestErrorCodesThroughTheApi:
    def test_unauthenticated_is_401_with_header(self, client: Client) -> None:
        response = client.get("/api/v1/users/me/")

        assert response.status_code == HTTPStatus.UNAUTHORIZED
        assert response.headers["WWW-Authenticate"] == "X-Session-Token"
        assert response.json() == {
            "code": "not_authenticated",
            "detail": "Unauthorized",
        }

    def test_a_page_above_the_cap_is_400_validation_error(
        self, user_client: Client
    ) -> None:
        response = user_client.get("/api/v1/users/?page=1001")

        assert response.status_code == HTTPStatus.BAD_REQUEST
        assert response.json()["code"] == "validation_error"
        assert list(response.json()["fields"]) == ["page"]

    def test_unsupported_method_is_405(self, user: User, user_client: Client) -> None:
        response = user_client.delete(f"/api/v1/users/{user.public_id}/")

        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
        assert response.json() == {
            "code": "method_not_allowed",
            "detail": "Method not allowed",
        }

    def test_malformed_json_is_parse_error(
        self, user: User, user_client: Client
    ) -> None:
        response = user_client.patch(
            f"/api/v1/users/{user.public_id}/",
            data="{not json",
            content_type="application/json",
        )

        assert response.status_code == HTTPStatus.BAD_REQUEST
        # Ninja's message, not the JSON decoder's (docs/api.md#examples-by-status).
        assert response.json() == {
            "code": "parse_error",
            "detail": "Cannot parse request body",
        }

    def test_unsupported_media_type_is_415(
        self, user: User, user_client: Client
    ) -> None:
        response = user_client.patch(
            f"/api/v1/users/{user.public_id}/",
            data="name=Ada",
            content_type="text/plain",
        )

        assert response.status_code == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
        # The parser's message, not that of the 400 Ninja raises from it (ADR 0012).
        assert response.json() == {
            "code": "unsupported_media_type",
            "detail": 'Unsupported media type "text/plain" in request.',
        }

    def test_a_body_without_a_content_type_is_415(
        self, user: User, user_client: Client
    ) -> None:
        body = b'{"name": "Ada"}'
        # With no data, the test client sets no Content-Type; the body goes in
        # through the WSGI environ instead.
        environ: dict[str, Any] = {
            "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": BytesIO(body),
        }
        response = user_client.generic(
            "PATCH", f"/api/v1/users/{user.public_id}/", **environ
        )

        assert response.status_code == HTTPStatus.UNSUPPORTED_MEDIA_TYPE
        assert response.json() == {
            "code": "unsupported_media_type",
            "detail": 'Unsupported media type "" in request.',
        }

    def test_the_json_media_type_matches_in_any_case(
        self, user: User, user_client: Client
    ) -> None:
        # RFC 9110 section 8.3.1: the type and subtype are case-insensitive.
        response = user_client.patch(
            f"/api/v1/users/{user.public_id}/",
            data='{"name": "Ada"}',
            content_type="Application/JSON; charset=utf-8",
        )

        assert response.status_code == HTTPStatus.OK
        assert response.json()["name"] == "Ada"

    def test_not_acceptable_is_406(self, user_client: Client) -> None:
        response = user_client.get("/api/v1/users/me/", HTTP_ACCEPT="application/xml")

        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE
        assert response.json()["code"] == "not_acceptable"

    def test_too_long_name_is_a_field_error(
        self, user: User, user_client: Client
    ) -> None:
        response = user_client.patch(
            f"/api/v1/users/{user.public_id}/",
            {"name": "x" * 256},
            content_type="application/json",
        )

        assert response.status_code == HTTPStatus.BAD_REQUEST
        body = response.json()
        assert body["code"] == "validation_error"
        assert body["fields"]["name"][0] == {
            "code": "string_too_long",
            "detail": "String should have at most 255 characters",
        }
