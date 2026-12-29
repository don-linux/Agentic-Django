from __future__ import annotations

import pytest
from allauth.account.models import EmailAddress

from apps.users.forms import UserAdminChangeForm
from apps.users.forms import UserAdminCreationForm
from apps.users.models import User
from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD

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


class TestUserAdminChangeForm:
    def test_rejects_another_users_verified_address(self, user: User) -> None:
        # Not that user's User.email: only clean_email looks at addresses.
        EmailAddress.objects.create(
            user=UserFactory.create(),
            email="taken@tests.invalid",
            primary=False,
            verified=True,
        )
        form = UserAdminChangeForm(
            data={
                "email": "Taken@Tests.invalid",
                "name": "Updated",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
            },
            instance=user,
        )

        assert not form.is_valid()
        assert form.errors["email"] == ["A user with this email already exists."]
