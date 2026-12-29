"""
Sessions through a SECRET_KEY rotation (docs/security.md#rotating-secret_key).

While the old key is in SECRET_KEY_FALLBACKS a token keeps working, and keeps
working once the old key is gone if it was used meanwhile. A password change
still ends the other tokens during the rotation.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.conf import settings
from django.test import Client
from django.test import override_settings

from apps.users.models import User
from core.tests.accounts import log_in
from core.tests.accounts import session_token
from core.tests.accounts import verified_user

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/users/me/"
SESSION_URL = "/_allauth/app/v1/auth/session"
NEW_KEY = "rotated-" + "k" * 50


def _me(token: str) -> int:
    return Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code


def test_an_app_token_outlives_a_rotation_it_was_used_during() -> None:
    verified_user("an-older-account@example.com")
    token = session_token("a@example.com")
    old_key = settings.SECRET_KEY

    with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[old_key]):
        assert _me(token) == HTTPStatus.OK
        assert _me(token) == HTTPStatus.OK
        session = Client().get(SESSION_URL, HTTP_X_SESSION_TOKEN=token)
    with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[]):
        assert _me(token) == HTTPStatus.OK

    assert session.status_code == HTTPStatus.OK
    assert "session_token" not in session.json()["meta"]


@pytest.mark.parametrize("path", ["auth/sessions", "auth/login"])
def test_another_device_does_not_end_a_token_during_a_rotation(path: str) -> None:
    # Both make allauth read every session of the user.
    user = verified_user("a@example.com")
    phone, laptop = log_in(user), log_in(user)
    old_key = settings.SECRET_KEY

    with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[old_key]):
        if path == "auth/login":
            log_in(user)
        else:
            listed = Client().get(
                f"/_allauth/app/v1/{path}", headers={"X-Session-Token": phone}
            )
            assert len(listed.json()["data"]) == 2
        assert _me(laptop) == HTTPStatus.OK


def test_a_password_change_during_a_rotation_still_ends_other_tokens() -> None:
    token = session_token("a@example.com")
    user = User.objects.get(email="a@example.com")
    old_key = settings.SECRET_KEY

    with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[old_key]):
        user.set_password("another password 1234")
        user.save(update_fields=["password"])

        assert _me(token) == HTTPStatus.UNAUTHORIZED


def test_a_browser_session_outlives_a_rotation_without_a_new_cookie() -> None:
    # A Server Component forwards the visitor's cookie and cannot store a new one.
    browser = Client()
    browser.force_login(verified_user("b@example.com"))
    cookie = f"sessionid={browser.cookies['sessionid'].value}"
    old_key = settings.SECRET_KEY

    with override_settings(SECRET_KEY=NEW_KEY, SECRET_KEY_FALLBACKS=[old_key]):
        answers = [Client().get(ME_URL, headers={"Cookie": cookie}) for _ in range(2)]

    assert [answer.status_code for answer in answers] == [HTTPStatus.OK] * 2
