"""The API docs and schema endpoints as a client sees them: access and negotiation."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from core.tests.accounts import session_token

if TYPE_CHECKING:
    from django.test import Client

    from apps.users.models import User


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
