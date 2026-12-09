"""No password may contain the name of this service (docs/security.md#passwords)."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.contrib.auth.password_validation import password_validators_help_texts
from django.core.exceptions import ValidationError
from django.test import Client

from core.password_validation import ContextWordsValidator
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

SIGNUP_URL = "/_allauth/app/v1/auth/signup"
CHANGE_URL = "/_allauth/app/v1/account/password/change"
CODE = "password_has_context_word"


@pytest.mark.parametrize(
    "password",
    ["acmecloud-staple", "ACME CLOUD staple", "4cme-Cl0ud!-staple", "my-@cm3$-thing"],
)
def test_a_password_with_a_context_word_is_refused(password: str) -> None:
    validator = ContextWordsValidator(["Acme Cloud", "Acmes"])

    with pytest.raises(ValidationError) as excinfo:
        validator.validate(password)

    assert excinfo.value.code == CODE


def test_a_password_without_one_is_accepted() -> None:
    ContextWordsValidator(["Acme Cloud", "Acmes"]).validate(PASSWORD)


def test_words_shorter_than_four_characters_are_ignored() -> None:
    validator = ContextWordsValidator(["App", "Acme"])

    validator.validate("my-app-staple-battery")
    with pytest.raises(ValidationError):
        validator.validate("my-acme-staple-battery")


def test_the_words_come_from_the_setting_by_default(settings: Settings) -> None:
    settings.PASSWORD_CONTEXT_WORDS = ("Globex",)

    with pytest.raises(ValidationError):
        ContextWordsValidator().validate("Gl0bex-Battery-Staple")


@pytest.mark.django_db
def test_signup_refuses_the_service_name_in_a_password() -> None:
    response = Client().post(
        SIGNUP_URL,
        {"email": "new@example.com", "password": f"Pr0ject-{PASSWORD}"},
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert [
        (error["code"], error["message"]) for error in response.json()["errors"]
    ] == [(CODE, "This password contains the name of this service.")]


@pytest.mark.django_db
def test_a_password_change_refuses_the_service_name() -> None:
    token = log_in(verified_user("a@example.com"))

    response = Client().post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": f"My-PROJECT-{PASSWORD}"},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=token,
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert [error["code"] for error in response.json()["errors"]] == [CODE]


def test_the_password_rules_shown_to_a_user_include_the_service_name_rule() -> None:
    assert (
        "Your password cannot contain the name of this service."
        in password_validators_help_texts()
    )
