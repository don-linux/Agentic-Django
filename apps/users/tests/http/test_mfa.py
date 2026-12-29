"""allauth.mfa ships installed but off (docs/auth/README.md#mfa): no authenticator
route is mounted."""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.test import Client

from core.tests.accounts import session_token

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("authenticator", ["totp", "recovery-codes", "webauthn"])
def test_authenticator_routes_are_not_mounted(authenticator: str) -> None:
    token = session_token("mfa@example.com")

    response = Client().post(
        f"/_allauth/app/v1/account/authenticators/{authenticator}",
        {"code": "123456"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["code"] == "not_found"
