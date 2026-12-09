"""The API docs and schema endpoints as a client sees them: access and negotiation."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from core.tests.accounts import session_token

if TYPE_CHECKING:
    from django.test import Client

    from apps.users.models import User


def _assert_json_error(response, status: HTTPStatus, code: str) -> None:
    assert response.status_code == status
    assert response.headers["Content-Type"].startswith("application/json")
    assert response.json()["code"] == code


def test_api_docs_accessible_by_admin(admin_client) -> None:
    url = "/api/v1/docs/"
    response = admin_client.get(url)
    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_api_docs_and_schema_require_authentication(client) -> None:
    _assert_json_error(
        client.get("/api/v1/docs/"),
        HTTPStatus.UNAUTHORIZED,
        "not_authenticated",
    )
    _assert_json_error(
        client.get("/api/v1/schema/"),
        HTTPStatus.UNAUTHORIZED,
        "not_authenticated",
    )


@pytest.mark.django_db
def test_api_docs_and_schema_forbid_non_admin_users(user_client: Client) -> None:
    _assert_json_error(
        user_client.get("/api/v1/docs/"),
        HTTPStatus.FORBIDDEN,
        "permission_denied",
    )
    _assert_json_error(
        user_client.get("/api/v1/schema/"),
        HTTPStatus.FORBIDDEN,
        "permission_denied",
    )


@pytest.mark.django_db
def test_a_staff_token_opens_the_docs_next_to_another_users_session(
    client: Client, user: User
) -> None:
    # The X-Session-Token comes first, as on every API route: a non-staff
    # session cookie in the same browser does not hide a staff token.
    client.force_login(user)
    staff_token = session_token("docs-staff@example.com", is_staff=True)
    response = client.get("/api/v1/schema/", headers={"X-Session-Token": staff_token})
    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_a_superuser_without_staff_opens_the_docs(client: Client) -> None:
    # The rule of the API's session cookie, Ninja's SessionAuthIsStaff: staff
    # or superuser. The admin itself still wants is_staff.
    token = session_token("docs-root@example.com", is_superuser=True, is_staff=False)
    response = client.get("/api/v1/schema/", headers={"X-Session-Token": token})
    assert response.status_code == HTTPStatus.OK


def test_the_published_name_example_is_accepted_and_stored(
    admin_client: Client, user_client: Client
) -> None:
    schemas = admin_client.get("/api/v1/schema/").json()["components"]["schemas"]
    example = schemas["UserUpdateIn"]["properties"]["name"]["examples"][0]

    response = user_client.patch(
        "/api/v1/users/me/", {"name": example}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == example
    assert schemas["UserOut"]["properties"]["name"]["examples"] == [example]
