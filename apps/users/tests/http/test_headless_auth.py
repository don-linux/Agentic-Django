from __future__ import annotations

import importlib
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client
from django.test import override_settings
from django.urls import clear_url_caches

import config.urls
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.accounts import emailed_code
from core.tests.accounts import post_login
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
LOGIN_URL = "/_allauth/app/v1/auth/login"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_CONFIRM_URL = "/_allauth/app/v1/auth/password/reset"
ORIGIN = "http://localhost:3000"


def _pending_verify_email(payload: dict) -> bool:
    flows = payload["data"]["flows"]
    return any(
        flow["id"] == "verify_email" and flow.get("is_pending") for flow in flows
    )


def test_root_returns_not_found_when_debug_is_false(client: Client) -> None:
    response = client.get("/")

    assert response.status_code == HTTPStatus.NOT_FOUND


def test_root_redirects_to_admin_when_debug_is_true(client: Client) -> None:
    try:
        with override_settings(DEBUG=True):
            importlib.reload(config.urls)
            clear_url_caches()
            response = client.get("/")
    finally:
        importlib.reload(config.urls)
        clear_url_caches()

    assert response.status_code == HTTPStatus.FOUND
    assert response.headers["Location"] == "/admin/"


def test_allauth_html_pages_are_not_mounted(client: Client) -> None:
    # Headless only: allauth's HTML pages are not mounted.
    assert client.get("/accounts/login/").status_code == HTTPStatus.NOT_FOUND
    assert client.get("/accounts/signup/").status_code == HTTPStatus.NOT_FOUND


def test_signup_ignores_privilege_fields_in_the_body(client: Client) -> None:
    client.post(
        SIGNUP_URL,
        {
            "email": "climber@example.com",
            "password": PASSWORD,
            "is_staff": True,
            "is_superuser": True,
            "is_active": False,
        },
        content_type="application/json",
    )

    user = User.objects.get(email="climber@example.com")
    assert (user.is_staff, user.is_superuser, user.is_active) == (False, False, True)
    assert not EmailAddress.objects.get(user=user).verified


def test_signup_respects_closed_registration(
    settings: Settings, client: Client
) -> None:
    settings.ACCOUNT_SIGNUP_ENABLED = False

    response = client.post(
        SIGNUP_URL,
        {"email": "closed@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert not User.objects.filter(email="closed@example.com").exists()


@pytest.mark.parametrize("letter", ["\u0130", "\u0131"], ids=["dotted", "dotless"])
def test_an_address_smtp_cannot_deliver_to_is_refused(
    client: Client, letter: str
) -> None:
    # Django's validator accepts a Turkish i before the @; its SMTP backend raises.
    response = client.post(
        SIGNUP_URL,
        {"email": f"{letter}lker@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert [e["param"] for e in response.json()["errors"]] == ["email"]


def test_a_unicode_spelling_of_an_address_does_not_log_in() -> None:
    # Failed logins are counted per spelling: one that opened the account would let
    # a guesser start a new count.
    verified_user("alice@example.com")

    response = post_login("alice@ex\uff41mple.com", PASSWORD)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["errors"][0]["code"] == "email_password_mismatch"


def test_unverified_login_is_not_authenticated() -> None:
    user = UserFactory.create(email="pending@example.com", password=PASSWORD)
    EmailAddress.objects.create(
        user=user,
        email=user.email,
        primary=True,
        verified=False,
    )
    login = post_login(user.email, PASSWORD)

    assert login.status_code == HTTPStatus.UNAUTHORIZED
    payload = login.json()
    assert payload["meta"]["is_authenticated"] is False
    assert _pending_verify_email(payload)


def test_pending_signup_token_does_not_authenticate_api_requests() -> None:
    client = Client()
    signup = client.post(
        SIGNUP_URL,
        {"email": "unverified-token@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    pending_token = signup.json()["meta"]["session_token"]

    me = Client().get("/api/v1/users/me/", HTTP_X_SESSION_TOKEN=pending_token)

    assert me.status_code == HTTPStatus.UNAUTHORIZED


def test_mixed_case_signup_and_login() -> None:
    client = Client()
    signup = client.post(
        SIGNUP_URL,
        {"email": "Mixed.User@Example.COM", "password": PASSWORD},
        content_type="application/json",
    )
    assert signup.status_code == HTTPStatus.UNAUTHORIZED
    assert User.objects.filter(email="mixed.user@example.com").exists()

    verified = client.post(
        VERIFY_URL,
        {"key": emailed_code()},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=signup.json()["meta"]["session_token"],
    )
    assert verified.status_code == HTTPStatus.OK

    login = post_login("MIXED.user@example.com", PASSWORD)
    assert login.status_code == HTTPStatus.OK
    assert login.json()["meta"]["is_authenticated"] is True


def test_allauth_preflight_allows_configured_origin(
    client: Client, settings: Settings
) -> None:
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    response = client.options(
        LOGIN_URL,
        HTTP_ORIGIN=ORIGIN,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-session-token,content-type",
    )

    assert response.headers["Access-Control-Allow-Origin"] == ORIGIN
    allowed_headers = response.headers["Access-Control-Allow-Headers"].lower()
    assert "x-session-token" in allowed_headers


def test_admin_preflight_has_no_cors(client: Client, settings: Settings) -> None:
    settings.CORS_ALLOWED_ORIGINS = [ORIGIN]
    response = client.options(
        "/admin/login/",
        HTTP_ORIGIN=ORIGIN,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
    )

    assert "Access-Control-Allow-Origin" not in response.headers


def test_login_and_session_identify_the_user_by_public_uuid(
    client: Client,
) -> None:
    user = verified_user("uuid@example.com")

    login = post_login(user.email, PASSWORD)
    session = client.get(
        "/_allauth/app/v1/auth/session",
        HTTP_X_SESSION_TOKEN=login.json()["meta"]["session_token"],
    )

    for response in (login, session):
        assert response.status_code == HTTPStatus.OK
        payload_user = response.json()["data"]["user"]
        assert payload_user["id"] == str(user.public_id)
        assert payload_user["id"] != user.pk


def _pending_reset(email: str) -> Client:
    """A client with the session of a password reset asked for `email`."""
    client = Client(raise_request_exception=False)
    requested = client.post(
        RESET_REQUEST_URL, {"email": email}, content_type="application/json"
    )
    token = requested.json()["meta"]["session_token"]
    client.defaults["HTTP_X_SESSION_TOKEN"] = token
    return client


def _wrong_key_check(email: str) -> tuple[int, dict]:
    response = _pending_reset(email).get(
        RESET_CONFIRM_URL, HTTP_X_PASSWORD_RESET_KEY="WRONG-CODE"
    )
    return response.status_code, response.json()


def _wrong_key_reset(email: str) -> tuple[int, dict]:
    response = _pending_reset(email).post(
        RESET_CONFIRM_URL,
        {"key": "WRONG-CODE", "password": "short"},
        content_type="application/json",
    )
    return response.status_code, response.json()


def test_a_wrong_reset_code_answers_alike_for_a_known_and_an_unknown_address() -> None:
    verified_user("has-account@example.com")

    known = _wrong_key_check("has-account@example.com")
    unknown = _wrong_key_check("no-account@example.com")

    assert known[0] == HTTPStatus.BAD_REQUEST
    assert unknown == known
    assert known[1]["errors"][0]["code"] == "incorrect_code"


def test_a_wrong_reset_post_answers_alike_for_a_known_and_an_unknown_address() -> None:
    # A weak password: one checked against the account before the code is right
    # would add errors only where the account exists (allauth 65.23.1 did).
    verified_user("has-account@example.com")

    known = _wrong_key_reset("has-account@example.com")
    unknown = _wrong_key_reset("no-account@example.com")

    assert known[0] == HTTPStatus.BAD_REQUEST
    assert unknown == known
    assert [error["code"] for error in known[1]["errors"]] == ["incorrect_code"]
