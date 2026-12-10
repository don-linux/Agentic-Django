"""
Weak passwords are refused wherever one is set: too long (over 256 characters),
common, or all digits (AUTH_PASSWORD_VALIDATORS, docs/security.md).
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.core.exceptions import ValidationError
from django.test import Client

from core.password_validation import MaximumLengthValidator
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
CHANGE_URL = "/_allauth/app/v1/account/password/change"
STRONG = "Correct-H0rse-Battery-"


def _password(length: int) -> str:
    return (STRONG * (length // len(STRONG) + 1))[:length]


def test_256_characters_are_accepted() -> None:
    MaximumLengthValidator().validate(_password(256))


def test_257_characters_are_refused() -> None:
    with pytest.raises(ValidationError) as excinfo:
        MaximumLengthValidator().validate(_password(257))

    assert excinfo.value.code == "password_too_long"
    assert "256" in excinfo.value.messages[0]


@pytest.mark.django_db
def test_signup_refuses_a_too_long_password() -> None:
    response = Client().post(
        SIGNUP_URL,
        {"email": "long-password@example.com", "password": _password(257)},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    codes = {error["code"] for error in response.json()["errors"]}
    assert "password_too_long" in codes


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("password", "code"),
    [
        ("qwertyuiop", "password_too_common"),
        ("84729163052", "password_entirely_numeric"),
    ],
)
def test_signup_refuses_a_common_or_numeric_password(password: str, code: str) -> None:
    response = Client().post(
        SIGNUP_URL,
        {"email": "weak-password@example.com", "password": password},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    codes = {error["code"] for error in response.json()["errors"]}
    assert code in codes


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("email", "name", "new_password"),
    [
        # Each password is close to one attribute only, so each case needs its own.
        ("turing@example.com", "Grace Hopper", "turing2026x"),
        ("qx7vz@example.com", "Grace Hopper", "grace-hopper-99"),
    ],
    ids=["close to the email", "close to the name"],
)
def test_a_password_change_refuses_a_password_close_to_the_user(
    email: str, name: str, new_password: str
) -> None:
    user = verified_user(email, name=name)
    token = log_in(user)

    response = Client().post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": new_password},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    codes = {error["code"] for error in response.json()["errors"]}
    assert codes == {"password_too_similar"}
