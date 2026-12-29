from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.test import Client

from apps.users.tests.factories import UserFactory

if TYPE_CHECKING:
    from apps.users.models import User

pytestmark = pytest.mark.django_db

LIST_URL = "/api/v1/users/"
ME_URL = "/api/v1/users/me/"


def _detail(user: User) -> str:
    return f"/api/v1/users/{user.public_id}/"


@pytest.mark.parametrize("path", [LIST_URL, ME_URL, "detail"])
def test_anonymous_requests_are_401(user: User, client: Client, path: str) -> None:
    url = _detail(user) if path == "detail" else path

    response = client.get(url)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json()["code"] == "not_authenticated"


@pytest.mark.parametrize("path", ["me", "detail"])
def test_a_user_reads_and_renames_themselves(
    user: User, user_client: Client, path: str
) -> None:
    url = ME_URL if path == "me" else _detail(user)

    read = user_client.get(url)
    renamed = user_client.patch(
        url, {"name": "Grace Hopper"}, content_type="application/json"
    )

    assert read.json() == {"id": str(user.public_id), "name": user.name}
    assert renamed.status_code == HTTPStatus.OK
    assert renamed.json() == {"id": str(user.public_id), "name": "Grace Hopper"}
    user.refresh_from_db()
    assert user.name == "Grace Hopper"


def test_the_list_is_paginated_and_holds_only_the_caller(
    user: User, user_client: Client
) -> None:
    UserFactory.create()

    response = user_client.get(LIST_URL)

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        "items": [{"id": str(user.public_id), "name": user.name}],
        "count": 1,
    }


def test_the_page_number_is_capped_and_the_page_size_cut(
    user_client: Client,
) -> None:
    # One page past the cap, OFFSET would not fit PostgreSQL's bigint: a 500.
    last = user_client.get(LIST_URL, {"page": 2**31 - 1, "page_size": 101})
    past = user_client.get(LIST_URL, {"page": 2**31})

    assert last.status_code == HTTPStatus.OK
    assert last.json() == {"items": [], "count": 1}
    assert past.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


def test_another_user_is_404(user_client: Client) -> None:
    other = UserFactory.create()

    read = user_client.get(_detail(other))
    renamed = user_client.patch(
        _detail(other), {"name": "Nope"}, content_type="application/json"
    )

    assert read.status_code == HTTPStatus.NOT_FOUND
    assert renamed.status_code == HTTPStatus.NOT_FOUND
    other.refresh_from_db()
    assert other.name != "Nope"


def test_staff_and_superuser_still_see_only_themselves() -> None:
    other = UserFactory.create()
    staff = UserFactory.create(is_staff=True, is_superuser=True)
    client = Client()
    client.force_login(staff)

    listed = client.get(LIST_URL)
    read = client.get(_detail(other))
    renamed = client.patch(
        _detail(other),
        {"name": "Nope"},
        content_type="application/json",
    )

    assert listed.status_code == HTTPStatus.OK
    assert listed.json()["count"] == 1
    assert listed.json()["items"][0]["id"] == str(staff.public_id)
    for response in (read, renamed):
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert response.json()["code"] == "not_found"


def test_the_integer_pk_is_no_id(user: User, user_client: Client) -> None:
    response = user_client.get(f"/api/v1/users/{user.pk}/")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY


@pytest.mark.parametrize(
    ("body", "error"),
    [
        ({"name": "Ada", "is_staff": True}, "extra_forbidden"),
        ({"name": "Ada", "id": "x"}, "extra_forbidden"),
        ({"name": None}, "string_type"),
        ({"name": "x" * 256}, "string_too_long"),
    ],
)
def test_an_invalid_patch_changes_nothing(
    user: User, user_client: Client, body: dict[str, object], error: str
) -> None:
    before = user.name

    response = user_client.patch(ME_URL, body, content_type="application/json")

    assert response.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert [item["type"] for item in response.json()["errors"]] == [error]
    user.refresh_from_db()
    assert user.name == before
    assert user.is_staff is False


def test_name_is_stored_as_sent_and_its_length_counts_spaces(
    user: User, user_client: Client
) -> None:
    padded = user_client.patch(
        ME_URL, {"name": "x" * 255 + " " * 10}, content_type="application/json"
    )
    spaced = user_client.patch(
        ME_URL, {"name": "  Ada  "}, content_type="application/json"
    )

    # maxLength is 255 in the contract: 265 characters are too many, even when
    # the last ten are spaces. A name that fits is kept as sent, not trimmed.
    assert padded.status_code == HTTPStatus.UNPROCESSABLE_ENTITY
    assert padded.json()["errors"][0]["type"] == "string_too_long"
    assert spaced.status_code == HTTPStatus.OK
    assert spaced.json()["name"] == "  Ada  "
    user.refresh_from_db()
    assert user.name == "  Ada  "


@pytest.mark.parametrize("path", ["me", "detail"])
def test_an_empty_patch_changes_nothing(
    user: User, user_client: Client, path: str
) -> None:
    url = ME_URL if path == "me" else _detail(user)

    response = user_client.patch(url, {}, content_type="application/json")

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == user.name


def test_an_undeclared_method_is_a_json_405(user_client: Client) -> None:
    response = user_client.delete(ME_URL)

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert set(response["Allow"].split(", ")) == {"GET", "PATCH"}
    assert response.json() == {
        "code": "method_not_allowed",
        "detail": "Method Not Allowed",
    }
