"""A session token from before authentication never becomes an authenticated one.

allauth issues a token for an unauthenticated flow (a signup waiting for its
code, a password reset). Django's login() gives the session a new key, so the
token a client held before, or one an attacker planted, is dead afterwards
(410). See docs/auth/threat-model.md#session-fixation.
"""

from __future__ import annotations

import re
from http import HTTPStatus

import pytest
from django.core import mail
from django.test import Client

from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
LOGIN_URL = "/_allauth/app/v1/auth/login"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
SESSION_URL = "/_allauth/app/v1/auth/session"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
ME_URL = "/api/v1/users/me/"


def _code() -> str:
    match = re.search(r"(?m)^([A-Z0-9]{4}-[A-Z0-9]{4})$", str(mail.outbox[-1].body))
    assert match is not None
    return match.group(1)


def _status(token: str, url: str = SESSION_URL) -> int:
    return Client().get(url, HTTP_X_SESSION_TOKEN=token).status_code


def test_verifying_the_signup_code_issues_a_new_token_and_ends_the_old_one() -> None:
    signup = Client().post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": PASSWORD},
        content_type="application/json",
    )
    pending = signup.json()["meta"]["session_token"]

    verified = Client().post(
        VERIFY_URL,
        {"key": _code()},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=pending,
    )

    assert verified.status_code == HTTPStatus.OK, verified.content
    authenticated = verified.json()["meta"]["session_token"]
    assert authenticated != pending
    assert _status(pending) == HTTPStatus.GONE
    assert _status(pending, ME_URL) == HTTPStatus.UNAUTHORIZED
    assert _status(authenticated, ME_URL) == HTTPStatus.OK


def test_a_planted_unauthenticated_token_is_replaced_at_login() -> None:
    verified_user("victim@example.com")
    # Any anonymous client can get a token: a reset request hands one out.
    planted = Client().post(
        RESET_REQUEST_URL,
        {"email": "victim@example.com"},
        content_type="application/json",
    )
    token = planted.json()["meta"]["session_token"]

    login = Client().post(
        LOGIN_URL,
        {"email": "victim@example.com", "password": PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert login.status_code == HTTPStatus.OK, login.content
    assert login.json()["meta"]["session_token"] != token
    assert _status(token) == HTTPStatus.GONE
    assert _status(token, ME_URL) == HTTPStatus.UNAUTHORIZED
