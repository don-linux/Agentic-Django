"""Account security events reach the log with the account's public id and no PII.

See docs/security.md#security-events.
"""

from __future__ import annotations

import json
import logging
import re
from http import HTTPStatus

import pytest
from allauth.account.signals import password_set
from axes.signals import user_locked_out
from django.contrib.sessions.backends.cached_db import SessionStore
from django.core import mail
from django.test import Client
from django.test import RequestFactory
from django.urls import reverse

from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.logging import JsonFormatter
from core.tests.accounts import LOGIN_URL
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

LOGGER = "apps.users.security"
WRONG_PASSWORD = "Wrong-H0rse-Battery"
NEW_PASSWORD = f"{PASSWORD}-changed"
SIGNUP_URL = "/_allauth/app/v1/auth/signup"
SESSION_URL = "/_allauth/app/v1/auth/session"
CHANGE_URL = "/_allauth/app/v1/account/password/change"
REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_CONFIRM_URL = "/_allauth/app/v1/auth/password/reset"
# allauth's default login_failed limit (5 per 5 minutes per address), which the
# template keeps: the sixth attempt is refused before any backend runs.
LOGIN_FAILURES_ALLOWED = 5
# Five failures lock the admin login (docs/security.md#admin-lockout).
ADMIN_FAILURE_LIMIT = 5


@pytest.fixture
def events(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.INFO, logger=LOGGER)
    return caplog


def _security(events: pytest.LogCaptureFixture) -> list[tuple[str, str, str]]:
    return [
        (r.levelname, r.__dict__["security_event"], r.__dict__["user_id"])
        for r in events.records
        if r.name == LOGGER
    ]


def _login(email: str, password: str) -> int:
    response = Client().post(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )
    return response.status_code


def _code() -> str:
    body = str(mail.outbox[-1].body)
    match = re.search(r"(?m)^([A-Z0-9]+(?:-[A-Z0-9]+)*)$", body)
    assert match is not None, body
    return match.group(1)


def test_a_failed_login_names_the_account_and_nothing_a_client_sent(
    events: pytest.LogCaptureFixture,
) -> None:
    user = verified_user("target@example.com")

    assert _login("target@example.com", WRONG_PASSWORD) == HTTPStatus.BAD_REQUEST

    assert _security(events) == [("WARNING", "login_failed", str(user.public_id))]
    (record,) = (r for r in events.records if r.name == LOGGER)
    line = JsonFormatter().format(record)
    fields = json.loads(line)
    assert fields["security_event"] == "login_failed"
    # The text a plain-text log shows names the same event and account.
    assert fields["message"] == f"Security event login_failed for user {user.public_id}"
    for secret in ("target@example.com", WRONG_PASSWORD, "127.0.0.1"):
        assert secret not in line


def test_a_failed_login_for_an_unknown_address_names_no_account(
    events: pytest.LogCaptureFixture,
) -> None:
    assert _login("nobody@example.com", WRONG_PASSWORD) == HTTPStatus.BAD_REQUEST

    assert _security(events) == [("WARNING", "login_failed", "-")]


def test_a_login_and_a_logout_are_logged(events: pytest.LogCaptureFixture) -> None:
    user = verified_user("member@example.com")
    token = log_in(user)

    Client(headers={"X-Session-Token": token}).delete(SESSION_URL)

    account = str(user.public_id)
    assert _security(events) == [
        ("INFO", "login", account),
        ("INFO", "logout", account),
    ]


def test_a_rate_limited_login_is_logged_apart_from_a_wrong_password(
    events: pytest.LogCaptureFixture,
) -> None:
    user = verified_user("sprayed@example.com")

    statuses = [
        _login("sprayed@example.com", WRONG_PASSWORD)
        for _ in range(LOGIN_FAILURES_ALLOWED + 1)
    ]

    assert statuses == [HTTPStatus.BAD_REQUEST] * (LOGIN_FAILURES_ALLOWED + 1)
    account = str(user.public_id)
    assert _security(events) == [
        ("WARNING", "login_failed", account)
    ] * LOGIN_FAILURES_ALLOWED + [("WARNING", "login_rate_limited", account)]


def test_an_admin_lockout_is_logged(events: pytest.LogCaptureFixture) -> None:
    staff = UserFactory.create(
        email="staff@example.com", password=PASSWORD, is_staff=True
    )
    client = Client()
    for _ in range(ADMIN_FAILURE_LIMIT):
        client.post(
            reverse("admin:login"),
            {"username": "staff@example.com", "password": WRONG_PASSWORD},
        )

    account = str(staff.public_id)
    logged = _security(events)
    assert logged.count(("WARNING", "login_failed", account)) == ADMIN_FAILURE_LIMIT
    assert logged.count(("WARNING", "admin_locked_out", account)) == 1


def test_an_admin_lockout_without_a_username_names_no_account(
    events: pytest.LogCaptureFixture,
) -> None:
    # axes sends username=None when the failed login named nobody.
    user_locked_out.send(
        sender=None, request=None, username=None, ip_address="127.0.0.1"
    )

    assert _security(events) == [("WARNING", "admin_locked_out", "-")]


def test_a_signup_is_logged(events: pytest.LogCaptureFixture) -> None:
    Client().post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": PASSWORD},
        content_type="application/json",
    )

    user = User.objects.get(email="new@example.com")
    assert _security(events) == [("INFO", "signup", str(user.public_id))]


def test_a_password_change_is_logged(events: pytest.LogCaptureFixture) -> None:
    user = verified_user("changer@example.com")
    client = Client(headers={"X-Session-Token": log_in(user)})

    changed = client.post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
    )

    assert changed.status_code == HTTPStatus.OK, changed.content
    assert ("INFO", "password_changed", str(user.public_id)) in _security(events)


# allauth's change_password limit: 5 per minute per user.
CHANGE_ATTEMPTS_ALLOWED = 5


def test_a_wrong_current_password_is_logged_until_the_rate_limit(
    events: pytest.LogCaptureFixture,
) -> None:
    user = verified_user("guesser@example.com")
    client = Client(headers={"X-Session-Token": log_in(user)})
    events.clear()

    statuses = [
        client.post(
            CHANGE_URL,
            {"current_password": WRONG_PASSWORD, "new_password": NEW_PASSWORD},
            content_type="application/json",
        ).status_code
        for _ in range(CHANGE_ATTEMPTS_ALLOWED + 1)
    ]

    assert statuses == [HTTPStatus.BAD_REQUEST] * CHANGE_ATTEMPTS_ALLOWED + [
        HTTPStatus.TOO_MANY_REQUESTS
    ]
    assert (
        _security(events)
        == [("WARNING", "current_password_rejected", str(user.public_id))]
        * CHANGE_ATTEMPTS_ALLOWED
    )


@pytest.mark.parametrize(
    "body",
    [
        {"current_password": PASSWORD, "new_password": "short"},
        {"new_password": NEW_PASSWORD},
    ],
    ids=["refused-new-password", "no-current-password"],
)
def test_a_change_refused_for_another_reason_is_not_a_wrong_current_password(
    events: pytest.LogCaptureFixture, body: dict[str, str]
) -> None:
    user = verified_user("weak-change@example.com")
    client = Client(headers={"X-Session-Token": log_in(user)})
    events.clear()

    refused = client.post(CHANGE_URL, body, content_type="application/json")

    assert refused.status_code == HTTPStatus.BAD_REQUEST
    assert _security(events) == []


def test_a_password_set_is_logged(events: pytest.LogCaptureFixture) -> None:
    # allauth sends password_set when an account without a usable password sets
    # one. The template cannot reach it until OAuth or MFA is on
    # (docs/email.md#templates), so the test sends allauth's signal itself.
    user = verified_user("passwordless@example.com")
    # allauth sends it from a signed-in request; allauth.usersessions records
    # that request's session.
    request = RequestFactory().post("/")
    request.user = user
    request.session = SessionStore()

    password_set.send(sender=User, request=request, user=user)

    assert _security(events) == [("INFO", "password_set", str(user.public_id))]


def test_a_password_reset_is_logged(events: pytest.LogCaptureFixture) -> None:
    user = verified_user("forgetful@example.com")
    client = Client()
    requested = client.post(
        RESET_REQUEST_URL,
        {"email": "forgetful@example.com"},
        content_type="application/json",
    )

    client.post(
        RESET_CONFIRM_URL,
        {"key": _code(), "password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=requested.json()["meta"]["session_token"],
    )

    assert _security(events) == [("INFO", "password_reset", str(user.public_id))]


def test_adding_confirming_and_removing_an_email_is_logged(
    events: pytest.LogCaptureFixture,
) -> None:
    user: User = verified_user("first@example.com")
    client = Client(headers={"X-Session-Token": log_in(user)})
    client.post(REAUTH_URL, {"password": PASSWORD}, content_type="application/json")
    second = {"email": "second@example.com"}

    client.post(EMAIL_URL, second, content_type="application/json")
    client.post(VERIFY_URL, {"key": _code()}, content_type="application/json")
    client.patch(
        EMAIL_URL, {**second, "primary": True}, content_type="application/json"
    )
    client.delete(
        EMAIL_URL, {"email": "first@example.com"}, content_type="application/json"
    )

    account = str(user.public_id)
    assert [e for e in _security(events) if e[1] != "login"] == [
        ("INFO", "reauthenticated", account),
        ("INFO", "email_added", account),
        ("INFO", "email_confirmed", account),
        ("INFO", "email_changed", account),
        ("INFO", "email_removed", account),
    ]


def test_a_reauthentication_is_logged_once(events: pytest.LogCaptureFixture) -> None:
    user = verified_user("again@example.com")
    client = Client(headers={"X-Session-Token": log_in(user)})
    events.clear()

    reauthenticated = client.post(
        REAUTH_URL, {"password": PASSWORD}, content_type="application/json"
    )

    assert reauthenticated.status_code == HTTPStatus.OK
    assert _security(events) == [("INFO", "reauthenticated", str(user.public_id))]


def test_a_wrong_verification_code_is_logged_for_its_account(
    events: pytest.LogCaptureFixture,
) -> None:
    signup = Client().post(
        SIGNUP_URL,
        {"email": "typo@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    events.clear()

    rejected = Client().post(
        VERIFY_URL,
        {"key": "AAAA-AAAA"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=signup.json()["meta"]["session_token"],
    )

    assert rejected.status_code == HTTPStatus.BAD_REQUEST, rejected.content
    user = User.objects.get(email="typo@example.com")
    assert _security(events) == [
        ("WARNING", "email_verification_code_rejected", str(user.public_id)),
    ]


def test_a_wrong_password_reset_code_is_logged_for_its_account(
    events: pytest.LogCaptureFixture,
) -> None:
    user = verified_user("guessed@example.com")
    requested = Client().post(
        RESET_REQUEST_URL,
        {"email": "guessed@example.com"},
        content_type="application/json",
    )
    events.clear()

    rejected = Client().post(
        RESET_CONFIRM_URL,
        {"key": "AAAA-AAAA", "password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=requested.json()["meta"]["session_token"],
    )

    assert rejected.status_code == HTTPStatus.BAD_REQUEST, rejected.content
    assert _security(events) == [
        ("WARNING", "password_reset_code_rejected", str(user.public_id)),
    ]
