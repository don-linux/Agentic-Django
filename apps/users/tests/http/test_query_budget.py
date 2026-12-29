"""
Exact query budgets per endpoint (AGENTS.md, Testing).

Measured with the test cache (LocMem), through user_client, which is logged in as an
app client is: allauth's login, then X-Session-Token. Production has the same shape:
Valkey serves the throttles and the rate limits, so none of them adds a query.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.accounts import LOGIN_URL
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django import DjangoAssertNumQueries

    from apps.users.models import User
    from conftest import ConstantQueriesCheck

pytestmark = pytest.mark.django_db


@pytest.fixture
def budget_user() -> User:
    return verified_user("budget@example.com")


def test_me_budget(
    user_client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    # The session twice (allauth checks that it exists, then loads it) and the user: the
    # view serializes request.user instead of loading it again.
    with django_assert_num_queries(3):
        user_client.get("/api/v1/users/me/")


def test_list_budget(
    user_client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    # The session twice, the user, the page count, the page.
    with django_assert_num_queries(5):
        user_client.get("/api/v1/users/")


def test_detail_budget(
    user_client: Client, user: User, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    # The session twice, the user, then the object.
    with django_assert_num_queries(4):
        response = user_client.get(f"/api/v1/users/{user.public_id}/")
    assert response.status_code == HTTPStatus.OK


def test_update_budget(
    user_client: Client,
    user: User,
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    # The session twice, the user, the object, then the service: savepoint, the row's
    # lock, full_clean() uniqueness checks for email, public_id and the
    # case-insensitive email constraint, the UPDATE, and the savepoint release.
    with django_assert_num_queries(11):
        user_client.patch(
            f"/api/v1/users/{user.public_id}/",
            {"name": "New name"},
            content_type="application/json",
        )


def test_update_me_budget(
    user_client: Client, django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    # Same as the detail PATCH minus the object lookup: /me reuses request.user.
    with django_assert_num_queries(10):
        user_client.patch(
            "/api/v1/users/me/", {"name": "New name"}, content_type="application/json"
        )


def test_login_budget(
    budget_user: User,
    django_assert_max_num_queries: DjangoAssertNumQueries,
    client: Client,
) -> None:
    # An upper bound: allauth internals may change across patch releases (26
    # today). 8 of them are allauth.usersessions recording the new session: the
    # user's other rows, an UPDATE that finds none, then get_or_create's INSERT
    # inside its savepoints; 1 is the session limit finding none past it
    # (docs/security.md#session-list).
    with django_assert_max_num_queries(26):
        client.post(
            LOGIN_URL,
            {"email": budget_user.email, "password": PASSWORD},
            content_type="application/json",
        )


def test_list_query_count_does_not_grow_with_other_users(
    user_client: Client,
    assert_constant_queries: ConstantQueriesCheck,
) -> None:
    assert_constant_queries(
        lambda: user_client.get("/api/v1/users/"),
        lambda: UserFactory.create_batch(5),
    )


def test_admin_changelist_query_count_does_not_grow_with_users(
    admin_client: Client,
    assert_constant_queries: ConstantQueriesCheck,
) -> None:
    url = reverse("admin:users_user_changelist")
    # The first view records the admin's session (SessionRecordMiddleware).
    admin_client.get(url)
    assert_constant_queries(
        lambda: admin_client.get(url),
        lambda: UserFactory.create_batch(5),
    )


def test_admin_change_view_query_count_does_not_grow_with_users(
    admin_client: Client,
    user: User,
    assert_constant_queries: ConstantQueriesCheck,
) -> None:
    url = reverse("admin:users_user_change", args=[user.pk])
    # The first view fills the ContentType cache behind the permission widgets.
    admin_client.get(url)
    assert_constant_queries(
        lambda: admin_client.get(url),
        lambda: UserFactory.create_batch(5),
    )
