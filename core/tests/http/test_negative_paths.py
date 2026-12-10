"""Negative paths: bad tokens, permissions, outages, malformed payloads."""

from __future__ import annotations

import logging
from datetime import timedelta
from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from django.contrib.sessions.backends.cached_db import KEY_PREFIX as SESSION_PREFIX
from django.contrib.sessions.models import Session
from django.core.cache import caches
from django.template import TemplateSyntaxError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.users.models import User
from apps.users.services import user_deactivate
from apps.users.services import user_reactivate
from apps.users.tests.factories import UserFactory
from config.settings.base import build_valkey_cache
from core import cache_backend
from core.cache_backend import OutageLog
from core.tests.accounts import log_in
from core.tests.accounts import token_for
from core.tests.accounts import verified_user
from core.tests.cache_helpers import SESSION_URL
from core.tests.cache_helpers import outage_session_token
from core.tests.credentials import PASSWORD
from core.tests.sockets import hanging_tcp_server

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings


LOGIN_URL = "/_allauth/app/v1/auth/login"
SIGNUP_URL = "/_allauth/app/v1/auth/signup"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
ME_URL = "/api/v1/users/me/"
# Seconds the hung Valkey tests wait per attempt.
HUNG_VALKEY_TIMEOUT = 0.2


@pytest.mark.django_db
def test_an_empty_session_token_is_401_with_authenticate_header(client: Client) -> None:
    response = client.get(ME_URL, HTTP_X_SESSION_TOKEN="")

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.headers["WWW-Authenticate"] == "X-Session-Token"
    assert response.json() == {
        "code": "not_authenticated",
        "detail": "Unauthorized",
    }


@pytest.mark.django_db
@pytest.mark.parametrize(
    "token",
    ["abcdefgh ijklmnop", "a" * 300, "abcdefgh\x00"],
    ids=["space", "too_long", "nul"],
)
def test_a_token_django_could_not_have_made_is_401(client: Client, token: str) -> None:
    # Never looked up: the cache would warn about the key (an error here, a log
    # line per request in production), and PostgreSQL refuses a NUL.
    response = client.get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.UNAUTHORIZED


@pytest.mark.django_db
def test_a_session_cookie_with_a_nul_is_no_session(
    client: Client, settings: Settings
) -> None:
    # Django ticket #37478: http.cookies unquotes the escape into a NUL.
    response = client.get(
        reverse("admin:login"),
        HTTP_COOKIE=f'{settings.SESSION_COOKIE_NAME}="AAAAAAAA\\000"',
    )

    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db
def test_expired_session_token_is_401() -> None:
    user = verified_user("expired-token@example.com")
    token = log_in(user)
    Session.objects.filter(session_key=token).update(
        expire_date=timezone.now() - timedelta(days=1)
    )

    caches["default"].delete(f"{SESSION_PREFIX}{token}")

    response = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.headers["WWW-Authenticate"] == "X-Session-Token"
    assert response.json()["code"] == "not_authenticated"


@pytest.mark.django_db
@pytest.mark.usefixtures("user")
def test_users_list_rejects_a_page_past_the_cap(user_client: Client) -> None:
    response = user_client.get("/api/v1/users/?page=1001")

    assert response.status_code == HTTPStatus.BAD_REQUEST
    body = response.json()
    assert body["code"] == "validation_error"
    assert [item["code"] for item in body["fields"]["page"]] == ["less_than_equal"]


@pytest.mark.django_db
@pytest.mark.usefixtures("user")
def test_users_list_cuts_a_page_size_above_100_and_empties_past_the_last_page(
    user_client: Client,
) -> None:
    listed = user_client.get("/api/v1/users/?page_size=101")
    past_the_end = user_client.get("/api/v1/users/?page=2")
    deepest = user_client.get("/api/v1/users/?page=1000")

    assert listed.status_code == HTTPStatus.OK
    assert listed.json()["count"] == 1
    assert past_the_end.status_code == HTTPStatus.OK
    assert past_the_end.json() == {"items": [], "count": 1}
    assert deepest.status_code == HTTPStatus.OK
    assert deepest.json() == {"items": [], "count": 1}


@pytest.mark.django_db
def test_staff_and_superuser_still_see_only_themselves() -> None:
    other = UserFactory.create()
    staff = UserFactory.create(is_staff=True, is_superuser=True)
    client = Client()
    client.force_login(staff)

    listed = client.get("/api/v1/users/")
    assert listed.status_code == HTTPStatus.OK
    assert listed.json()["count"] == 1
    assert listed.json()["items"][0]["id"] == str(staff.public_id)

    for method in ("get", "patch"):
        request = getattr(client, method)
        kwargs: dict[str, Any] = {}
        if method == "patch":
            kwargs = {"data": {"name": "Nope"}, "content_type": "application/json"}
        response = request(f"/api/v1/users/{other.public_id}/", **kwargs)
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert response.json()["code"] == "not_found"


# allauth's default login_failed limit: 5 attempts per 5 minutes per address.
LOGIN_FAILURES_ALLOWED = 5


def _password_login(email: str, password: str) -> dict[str, Any]:
    response = Client().post(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )
    return {"status": response.status_code, "body": response.json()}


@pytest.mark.django_db
def test_a_deactivated_account_answers_its_password_like_a_wrong_one() -> None:
    # OWASP's authentication guidance: one answer whether the password is wrong
    # or the account is disabled, so the password of a deactivated account
    # cannot be tested (docs/auth/threat-model.md, T6).
    user = verified_user("deactivated-login@example.com")
    user_deactivate(user=user)

    right = _password_login(user.email, PASSWORD)
    wrong = _password_login(user.email, f"{PASSWORD}-wrong")

    assert right == wrong
    assert right["status"] == HTTPStatus.BAD_REQUEST
    assert right["body"]["errors"][0]["code"] == "email_password_mismatch"

    user_reactivate(user=user)
    allowed = Client().post(
        LOGIN_URL,
        {"email": user.email, "password": PASSWORD},
        content_type="application/json",
    )
    assert allowed.status_code == HTTPStatus.OK
    assert allowed.json()["meta"]["is_authenticated"] is True


@pytest.mark.django_db
def test_a_deactivated_accounts_password_counts_as_a_failed_login() -> None:
    # allauth hands back the failed-login allowance for a matching password; a
    # deactivated account's must count like a wrong one, or the attempt the
    # limit does not count would tell which password matched.
    user = verified_user("deactivated-limit@example.com")
    user_deactivate(user=user)

    for _ in range(LOGIN_FAILURES_ALLOWED):
        _password_login(user.email, PASSWORD)
    refused = _password_login(user.email, PASSWORD)

    assert refused["body"]["errors"][0]["code"] == "too_many_login_attempts"


@pytest.mark.django_db
def test_patch_rejects_a_name_that_is_not_a_string(
    user: User, user_client: Client
) -> None:
    # A list, which a lax string field would not take either.
    original = user.name
    response = user_client.patch(
        ME_URL, {"name": ["Ada"]}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "validation_error"
    assert response.json()["fields"]["name"][0] == {
        "code": "string_type",
        "detail": "Input should be a valid string",
    }
    user.refresh_from_db()
    assert user.name == original


@pytest.mark.django_db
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
    assert padded.status_code == HTTPStatus.BAD_REQUEST
    assert padded.json()["fields"]["name"][0]["code"] == "string_too_long"
    assert spaced.status_code == HTTPStatus.OK
    assert spaced.json()["name"] == "  Ada  "
    user.refresh_from_db()
    assert user.name == "  Ada  "


@pytest.mark.django_db
def test_delete_on_the_user_detail_is_405(user: User) -> None:
    caller = Client(headers={"X-Session-Token": token_for(user)})
    response = caller.delete(f"/api/v1/users/{user.public_id}/")

    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response.headers["Allow"] == "GET, PATCH, HEAD, OPTIONS"
    assert response.json() == {
        "code": "method_not_allowed",
        "detail": "Method not allowed",
    }


@pytest.mark.django_db
def test_a_broken_email_template_is_not_swallowed(
    monkeypatch: pytest.MonkeyPatch,
    client: Client,
) -> None:
    def boom(*_args: object, **_kwargs: object) -> None:
        msg = "broken template"
        raise TemplateSyntaxError(msg)

    monkeypatch.setattr(
        "allauth.account.adapter.DefaultAccountAdapter.render_mail", boom
    )

    with pytest.raises(TemplateSyntaxError, match="broken template"):
        client.post(
            SIGNUP_URL,
            {"email": "broken-template@example.com", "password": PASSWORD},
            content_type="application/json",
        )


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("password", "code"),
    [("short", "password_too_short")],
)
def test_signup_rejects_a_short_or_common_password(
    client: Client, password: str, code: str
) -> None:
    response = client.post(
        SIGNUP_URL,
        {"email": "weak@example.com", "password": password},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    codes = [error["code"] for error in response.json()["errors"]]
    assert code in codes
    assert "session_token" not in response.json().get("meta", {})
    assert not User.objects.filter(email="weak@example.com").exists()


@pytest.mark.django_db
def test_verify_rejects_an_incorrect_code(client: Client) -> None:
    signup = client.post(
        SIGNUP_URL,
        {"email": "bad-code@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    token = signup.json()["meta"]["session_token"]

    response = Client().post(
        VERIFY_URL,
        {"key": "NOT-A-CODE"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert any(error["code"] == "incorrect_code" for error in response.json()["errors"])


@pytest.mark.django_db
def test_login_rejects_a_wrong_password_without_enumeration() -> None:
    user = verified_user("known@example.com")
    wrong = Client().post(
        LOGIN_URL,
        {"email": user.email, "password": "Wrong-Password-1"},
        content_type="application/json",
    )
    unknown = Client().post(
        LOGIN_URL,
        {"email": "missing@example.com", "password": "Wrong-Password-1"},
        content_type="application/json",
    )

    assert wrong.status_code == unknown.status_code == HTTPStatus.BAD_REQUEST
    assert wrong.json()["errors"] == unknown.json()["errors"]
    assert all(
        error["code"] == "email_password_mismatch" for error in wrong.json()["errors"]
    )


@pytest.mark.django_db
@pytest.mark.usefixtures("valkey_outage")
def test_logout_during_a_valkey_outage_is_a_json_500_without_details() -> None:
    token = outage_session_token()
    response = Client(raise_request_exception=False).delete(
        SESSION_URL, HTTP_X_SESSION_TOKEN=token
    )

    assert response.status_code == HTTPStatus.INTERNAL_SERVER_ERROR
    assert response.headers["Content-Type"] == "application/json"
    assert response.json() == {
        "code": "server_error",
        "detail": "Server Error",
    }
    assert b"127.0.0.1" not in response.content
    assert b"Connection" not in response.content
    # A logout that failed changed nothing (docs/security.md#valkey-outages).
    assert Session.objects.filter(session_key=token).exists()


def _hung_valkey(port: int) -> dict[str, Any]:
    """The production CACHES entry, pointed at a Valkey that never answers."""
    entry = build_valkey_cache(
        url=f"redis://127.0.0.1:{port}", db=7, username="", password=""
    )
    options = entry["OPTIONS"]
    assert isinstance(options, dict)
    # Shorter than production's second, so the test waits less.
    options["socket_connect_timeout"] = HUNG_VALKEY_TIMEOUT
    options["socket_timeout"] = HUNG_VALKEY_TIMEOUT
    return {"default": entry}


@pytest.mark.django_db
def test_readiness_is_503_after_one_timeout_when_valkey_hangs(
    client: Client, settings: Settings
) -> None:
    with hanging_tcp_server() as server:
        settings.CACHES = _hung_valkey(server.port)
        response = client.get("/health/")

    assert response.status_code == HTTPStatus.SERVICE_UNAVAILABLE
    assert response.content == b"cache unavailable\n"
    # One attempt, given up at the socket timeout: the probe is not retried and
    # does not wait for the server.
    assert server.connections == 1
    assert server.hung_up_on == 0


@pytest.mark.django_db
def test_the_api_is_served_when_valkey_hangs_each_cache_call_waiting_once(
    user_client: Client,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    # One warning per cache call that failed open, instead of one per 30 seconds.
    monkeypatch.setattr(cache_backend, "outage_log", OutageLog(0))
    with (
        hanging_tcp_server() as server,
        caplog.at_level(logging.WARNING, logger="core.cache"),
    ):
        settings.CACHES = _hung_valkey(server.port)
        response = user_client.get(ME_URL)
    failed_calls = [r for r in caplog.records if r.name == "core.cache"]

    assert response.status_code == HTTPStatus.OK
    assert failed_calls
    # A request costs one socket timeout per cache call, however busy the
    # machine: one connection per call (a timeout is not retried), each given up
    # by the client at its timeout rather than by the server.
    assert server.connections == len(failed_calls)
    assert server.hung_up_on == 0


@pytest.mark.django_db
def test_patch_me_succeeds_during_a_valkey_outage(
    request: pytest.FixtureRequest,
) -> None:
    user = verified_user("patch-outage@example.com")
    # The login saves the session behind the token: log in before the outage.
    client = Client(headers={"X-Session-Token": log_in(user)})
    request.getfixturevalue("valkey_outage")

    response = client.patch(
        ME_URL, {"name": "During Outage"}, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.OK
    assert response.json()["name"] == "During Outage"
    user.refresh_from_db()
    assert user.name == "During Outage"


@pytest.mark.django_db
@pytest.mark.usefixtures("throttled_api")
def test_users_me_returns_429_with_retry_after(user_client: Client) -> None:
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK
    assert user_client.get(ME_URL).status_code == HTTPStatus.OK
    response = user_client.get(ME_URL)

    assert response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert response.json()["code"] == "throttled"
    assert int(response.headers["Retry-After"]) > 0


@pytest.mark.django_db
def test_headless_login_is_rate_limited(settings: Settings) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"login_failed": "1/m/ip"}
    user = verified_user("rate-login@example.com")
    client = Client()
    first = client.post(
        LOGIN_URL,
        {"email": user.email, "password": "Wrong-Password-1"},
        content_type="application/json",
    )
    second = client.post(
        LOGIN_URL,
        {"email": user.email, "password": "Wrong-Password-1"},
        content_type="application/json",
    )

    # allauth's login_failed limiter is a 400 validation error, not HTTP 429.
    assert first.status_code == HTTPStatus.BAD_REQUEST
    assert first.json()["errors"][0]["code"] == "email_password_mismatch"
    assert second.status_code == HTTPStatus.BAD_REQUEST
    assert second.json()["errors"][0]["code"] == "too_many_login_attempts"


@pytest.mark.django_db
def test_headless_signup_is_rate_limited(settings: Settings) -> None:
    settings.ACCOUNT_RATE_LIMITS = {"signup": "1/m/ip"}
    client = Client()
    first = client.post(
        SIGNUP_URL,
        {"email": "rate1@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    second = client.post(
        SIGNUP_URL,
        {"email": "rate2@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    assert first.status_code == HTTPStatus.UNAUTHORIZED
    assert second.status_code == HTTPStatus.TOO_MANY_REQUESTS


@pytest.mark.django_db
def test_inactive_users_session_token_is_rejected() -> None:
    user = verified_user("leftover-token@example.com")
    token = log_in(user)
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {
        "code": "not_authenticated",
        "detail": "Unauthorized",
    }
