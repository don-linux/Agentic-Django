"""With DEBUG on, an error an operation does not handle is still a JSON 500.

Ninja's default exception handler answers a text/plain 500 with DEBUG on, and
the request then commits what it wrote (ninja/errors.py, _default_exception).
The API re-raises always (core.api.exceptions), so Django answers the same
status with DEBUG on as off, in JSON on /api/ (ApiJsonErrorMiddleware), and
ATOMIC_REQUESTS rolls back.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.db import connection
from django.test import Client

from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.accounts import token_for

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

# transaction=True: the request's own atomic block is the outermost one, as on
# a server, so a rollback leaves nothing behind.
pytestmark = pytest.mark.django_db(transaction=True)

ME = "/api/v1/users/me/"


def _client(user: User) -> Client:
    return Client(
        raise_request_exception=False, headers={"X-Session-Token": token_for(user)}
    )


def test_an_unhandled_error_is_500_and_rolls_back_with_debug_on(
    settings: Settings, user: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.DEBUG = True
    monkeypatch.setitem(connection.settings_dict, "ATOMIC_REQUESTS", value=True)

    def write_then_fail(**_kwargs: object) -> User:
        UserFactory.create(email="partial@example.com")
        msg = "Failed after a write."
        raise RuntimeError(msg)

    monkeypatch.setattr("apps.users.api.views.user_update", write_then_fail)
    response = _client(user).patch(
        ME, data={"name": "Ada"}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.json()["code"] == "server_error"
    assert not User.objects.filter(email="partial@example.com").exists()
