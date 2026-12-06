"""Ninja routes look up by public_id, and are named after their functions.

Without url_name, Ninja names an operation's URL after its view function
(NinjaAPI.get_operation_url_name), so an operation id equal to its URL name
is the function's name: reverse("api:users_get") reads like the view. The
actions are list, get, create, update and delete (docs/api.md#paths).
"""

from __future__ import annotations

import pytest
from django.urls import Resolver404
from django.urls import resolve

from apps.users.tests.factories import UserFactory


@pytest.mark.django_db
def test_registered_routes_lookup_by_public_id() -> None:
    user = UserFactory.create()
    match = resolve(f"/api/v1/users/{user.public_id}/")
    assert match.view_name == "api:users_get"
    with pytest.raises(Resolver404):
        resolve(f"/api/v1/users/{user.pk}/")
