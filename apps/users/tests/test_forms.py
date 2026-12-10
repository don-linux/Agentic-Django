from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress

from apps.users.forms import UserAdminChangeForm
from apps.users.forms import UserAdminCreationForm
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.django_db


def _creation_form(email: str) -> UserAdminCreationForm:
    return UserAdminCreationForm(
        {
            "email": email,
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )


def _email_error_codes(form: UserAdminCreationForm) -> list[str | None]:
    return [error.code for error in form.errors.as_data().get("email", [])]


class TestUserAdminCreationForm:
    @pytest.mark.parametrize("transform", [str.lower])
    def test_duplicate_email_rejected_case_insensitively(
        self,
        user: User,
        transform: Callable[[str], str],
    ) -> None:
        form = UserAdminCreationForm(
            {
                "email": transform(user.email),
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )

        assert not form.is_valid()
        assert len(form.errors) == 1
        assert "email" in form.errors
        assert form.errors["email"][0] == "A user with this email already exists."
        assert _email_error_codes(form) == ["unique"]

    def test_an_email_stored_in_another_case_blocks_it(self) -> None:
        other = UserFactory.create()
        # update() writes around User.clean, as an import may: the case stays.
        User.objects.filter(pk=other.pk).update(email="Shared@Tests.invalid")

        form = _creation_form("shared@tests.invalid")

        assert not form.is_valid()
        assert _email_error_codes(form) == ["unique"]

    def test_an_unverified_or_another_verified_address_does_not_block_it(
        self,
    ) -> None:
        other = UserFactory.create()
        EmailAddress.objects.create(
            user=other, email="pending@tests.invalid", primary=False, verified=False
        )
        EmailAddress.objects.create(
            user=other, email="kept@tests.invalid", primary=False, verified=True
        )

        form = _creation_form("pending@tests.invalid")

        assert form.is_valid(), form.errors

    def test_valid_form_normalizes_email_to_lowercase(self) -> None:
        form = UserAdminCreationForm(
            {
                "email": "  New.Admin@Example.COM  ",
                "usable_password": "true",
                "password1": PASSWORD,
                "password2": PASSWORD,
            },
        )

        assert form.is_valid(), form.errors
        created = form.save()
        assert created.email == "new.admin@example.com"


class TestUserAdminChangeForm:
    def test_rejects_case_insensitive_collision_with_other_user(
        self,
        user: User,
    ) -> None:
        other = UserFactory.create(email="other@example.com")
        form = UserAdminChangeForm(
            data={
                "email": user.email.upper(),
                "name": "Updated",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
            },
            instance=other,
        )

        assert not form.is_valid()
        assert "email" in form.errors
        assert form.errors["email"][0] == "A user with this email already exists."
