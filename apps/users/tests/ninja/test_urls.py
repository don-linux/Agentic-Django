"""The users routes are named after their operations' functions (Ninja's default).

Ninja names each operation's URL after its view function when url_name is
not given (ninja/router.py, NinjaAPI.get_operation_url_name). A path with
several operations has one URL pattern per operation, all with the same
route: reverse() finds the route by any of the names, and resolve() gives
the name of the first operation registered, the GET.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.urls import Resolver404
from django.urls import resolve
from django.urls import reverse

if TYPE_CHECKING:
    from apps.users.models import User


@pytest.mark.parametrize("name", ["users_get", "users_update"])
def test_user_detail(user: User, name: str):
    detail_path = f"/api/v1/users/{user.public_id}/"

    assert reverse(f"api:{name}", kwargs={"id": user.public_id}) == detail_path
    assert resolve(detail_path).view_name == "api:users_get"


def test_user_detail_does_not_route_integer_pks(user: User):
    with pytest.raises(Resolver404):
        resolve(f"/api/v1/users/{user.pk}/")


def test_user_list():
    assert reverse("api:users_list") == "/api/v1/users/"
    assert resolve("/api/v1/users/").view_name == "api:users_list"


@pytest.mark.parametrize("name", ["users_me_get", "users_me_update"])
def test_user_me(name: str):
    assert reverse(f"api:{name}") == "/api/v1/users/me/"
    assert resolve("/api/v1/users/me/").view_name == "api:users_me_get"
