"""manage.py anonymize_user: the operator's way to run user_anonymize."""

from __future__ import annotations

import uuid
from http import HTTPStatus
from io import StringIO
from unittest import mock

import pytest
from allauth.account.models import EmailAddress
from django.core.management import CommandError
from django.core.management import call_command
from django.test import Client

from apps.users.management.commands import anonymize_user
from core.exceptions import ApplicationError
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

pytestmark = pytest.mark.django_db

EMAIL = "erase-me@example.com"
LOGIN_URL = "/_allauth/app/v1/auth/login"
ME_URL = "/api/v1/users/me/"


def _run(*args: str) -> str:
    out = StringIO()
    call_command("anonymize_user", *args, stdout=out)
    return out.getvalue()


def test_noinput_with_the_email_erases_the_person_and_keeps_the_row() -> None:
    user = verified_user(EMAIL, name="Ada Lovelace")
    token = log_in(user)

    output = _run(str(user.public_id), "--noinput", "--confirm", EMAIL)

    user.refresh_from_db()
    assert f"Anonymized user {user.public_id}." in output
    assert user.email == f"deleted-{user.public_id}@anonymized.invalid"
    assert user.name == ""
    assert user.is_active is False
    assert not EmailAddress.objects.filter(email=EMAIL).exists()
    # Signed out everywhere, and the old credentials no longer log in.
    assert Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code == (
        HTTPStatus.UNAUTHORIZED
    )
    login = Client().post(
        LOGIN_URL,
        {"email": EMAIL, "password": PASSWORD},
        content_type="application/json",
    )
    assert login.status_code == HTTPStatus.BAD_REQUEST


def test_a_rule_that_refuses_is_a_command_error() -> None:
    # A project's own rule, such as docs/cookbook/organizations.md.
    user = verified_user(EMAIL)
    error = ApplicationError("Name another owner first.", code="owner_required")

    with (
        mock.patch.object(anonymize_user, "user_anonymize", side_effect=error),
        pytest.raises(CommandError, match="Name another owner first"),
    ):
        _run(str(user.public_id), "--noinput", "--confirm", EMAIL)


def test_the_interactive_prompt_takes_the_email() -> None:
    user = verified_user(EMAIL)

    with mock.patch("builtins.input", return_value=f"  {EMAIL.upper()} "):
        _run(str(user.public_id))

    user.refresh_from_db()
    assert user.email != EMAIL


def test_a_wrong_confirmation_changes_nothing() -> None:
    user = verified_user(EMAIL, name="Ada Lovelace")

    with pytest.raises(CommandError, match="does not match"):
        _run(str(user.public_id), "--noinput", "--confirm", "someone@example.com")

    user.refresh_from_db()
    assert (user.email, user.name, user.is_active) == (EMAIL, "Ada Lovelace", True)


@pytest.mark.parametrize(
    ("public_id", "message"),
    [
        (str(uuid.uuid4()), "No user has that public id"),
        ("not-a-uuid", "invalid UUID value"),
    ],
    ids=["unknown", "malformed"],
)
def test_the_id_of_nobody_is_refused(public_id: str, message: str) -> None:
    user = verified_user(EMAIL)

    with pytest.raises(CommandError, match=message):
        _run(public_id, "--noinput", "--confirm", EMAIL)

    user.refresh_from_db()
    assert user.email == EMAIL
