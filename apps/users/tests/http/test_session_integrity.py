"""What allauth's sessions allow by themselves and this project does not."""

from __future__ import annotations

from http import HTTPStatus
from pkgutil import resolve_name
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from allauth.account.signals import user_logged_in
from allauth.usersessions.models import UserSession
from django.conf import settings
from django.core import mail
from django.test import Client
from django.urls import reverse

from apps.users.models import User
from apps.users.services import user_anonymize
from apps.users.services import user_sign_out
from apps.users.tests.factories import UserFactory
from core.tests.accounts import log_in
from core.tests.accounts import post_login
from core.tests.accounts import session_token
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from collections.abc import Iterator

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/users/me/"
SESSION_URL = "/_allauth/app/v1/auth/session"
PASSWORD_URL = "/_allauth/app/v1/account/password/change"
EMAIL = "owner@example.com"
SECOND_EMAIL = "second@example.com"


def _erase(email: str = EMAIL) -> None:
    user_anonymize(user=User.objects.get(email=email))


def _assert_erased() -> None:
    user = User.objects.get()
    assert not user.is_active
    assert not user.has_usable_password()
    assert (user.email.partition("-")[0], user.name) == ("deleted", "")
    assert not EmailAddress.objects.exists()
    assert not UserSession.objects.exists()


@pytest.mark.parametrize(
    ("writer", "url", "body"),
    [
        ("apps.users.api.views.user_update", ME_URL, {"name": "Ada Lovelace"}),
        (
            "apps.users.views.EmailView.patch",
            "/_allauth/app/v1/account/email",
            {"email": SECOND_EMAIL, "primary": True},
        ),
    ],
)
def test_a_request_that_crosses_an_erasure_writes_nothing_back(
    monkeypatch: pytest.MonkeyPatch, writer: str, url: str, body: dict[str, object]
) -> None:
    user = verified_user(EMAIL, name="Ada")
    EmailAddress.objects.create(user=user, email=SECOND_EMAIL, verified=True)
    client = Client(headers={"X-Session-Token": log_in(user)})
    write = resolve_name(writer)

    def erased_meanwhile(*args: object, **kwargs: object) -> object:
        # Another request erases the account after this one was authenticated.
        _erase()
        return write(*args, **kwargs)

    monkeypatch.setattr(writer, erased_meanwhile)

    response = client.patch(url, body, content_type="application/json")

    assert response.status_code == HTTPStatus.FORBIDDEN
    _assert_erased()


def test_a_password_change_does_not_undo_an_erasure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = Client(headers={"X-Session-Token": session_token(EMAIL, name="Ada")})
    set_password = User.set_password

    def erased_meanwhile(user: User, password: str | None) -> None:
        # Another request erases the account while this one hashes the password.
        monkeypatch.setattr(User, "set_password", set_password)
        _erase()
        user.set_password(password)

    monkeypatch.setattr(User, "set_password", erased_meanwhile)

    response = client.post(
        PASSWORD_URL,
        {"current_password": PASSWORD, "new_password": "Another-H0rse-Battery"},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    _assert_erased()


def test_a_password_change_does_not_give_back_a_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = Client(headers={"X-Session-Token": session_token(EMAIL)})
    User.objects.update(is_staff=True)
    set_password = User.set_password

    def demoted_meanwhile(user: User, password: str | None) -> None:
        User.objects.update(is_staff=False)
        set_password(user, password)

    monkeypatch.setattr(User, "set_password", demoted_meanwhile)

    response = client.post(
        PASSWORD_URL,
        {"current_password": PASSWORD, "new_password": "Another-H0rse-Battery"},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.OK
    assert not User.objects.get().is_staff


def test_a_login_that_crosses_an_erasure_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verified_user(EMAIL, name="Ada")
    check_password = User.check_password

    def erased_meanwhile(user: User, raw_password: str) -> bool:
        monkeypatch.setattr(User, "check_password", check_password)
        matches = user.check_password(raw_password)
        _erase()
        return matches

    monkeypatch.setattr(User, "check_password", erased_meanwhile)

    assert post_login(EMAIL, PASSWORD).status_code == HTTPStatus.BAD_REQUEST
    _assert_erased()
    assert mail.outbox == []


@pytest.fixture
def _sessions_listed_during_a_login() -> Iterator[None]:
    # Listing the sessions deletes the row of any that is no longer signed in.
    def list_them(user: User, **_: object) -> None:
        UserSession.objects.purge_and_list(user)

    user_logged_in.connect(list_them)
    yield
    user_logged_in.disconnect(list_them)


@pytest.mark.usefixtures("_sessions_listed_during_a_login")
def test_a_login_stays_listed_when_another_request_lists_the_sessions() -> None:
    user = verified_user(EMAIL)
    client = Client(headers={"X-Session-Token": log_in(user)})

    assert UserSession.objects.filter(user=user).count() == 1
    user_sign_out(user=user)
    assert client.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED


def test_an_app_token_is_no_cookie() -> None:
    # The token is the session's key, and an app keeps it where scripts can read it:
    # as a cookie, a staff member's would open the admin.
    token = session_token(EMAIL, is_staff=True, is_superuser=True)
    thief = Client()
    thief.cookies[settings.SESSION_COOKIE_NAME] = token

    assert thief.get(reverse("admin:index")).status_code == HTTPStatus.FOUND
    assert thief.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    owner = Client(headers={"X-Session-Token": token})
    assert owner.get(ME_URL).status_code == HTTPStatus.OK


def test_a_cookie_is_no_app_token() -> None:
    # It would become an app's session, which lasts longer than a browser's.
    browser = Client()
    browser.force_login(UserFactory.create(is_staff=True))
    cookie = browser.cookies[settings.SESSION_COOKIE_NAME].value
    thief = Client(headers={"X-Session-Token": cookie})

    assert thief.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    assert thief.get(SESSION_URL).status_code == HTTPStatus.GONE
    assert browser.get(reverse("admin:index")).status_code == HTTPStatus.OK
