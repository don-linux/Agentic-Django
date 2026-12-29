from typing import override

from allauth.account.models import EmailAddress
from django import forms
from django.contrib.auth import forms as admin_forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.http import HttpRequest

from .models import User


def _clean_unique_email(
    form: admin_forms.UserChangeForm[User] | admin_forms.AdminUserCreationForm[User],
) -> str:
    email = User.objects.normalize_email(form.cleaned_data["email"])
    users = User.objects.filter(email__iexact=email)
    # Another user's verified secondary address counts too: the primary
    # address user_primary_email_sync creates is verified, and allauth allows
    # one verified EmailAddress per address (unique_verified_email).
    addresses = EmailAddress.objects.filter(email__iexact=email, verified=True)
    if form.instance.pk:
        users = users.exclude(pk=form.instance.pk)
        addresses = addresses.exclude(user_id=form.instance.pk)
    if users.exists() or addresses.exists():
        raise ValidationError(
            form.fields["email"].error_messages["unique"],
            code="unique",
        )
    return email


class SignupForm(forms.Form):
    """
    What allauth's signup lacks (ACCOUNT_SIGNUP_FORM_CLASS): it checks the password
    without the account, so one that repeats the email address would pass.
    """

    @override
    def clean(self) -> dict[str, object]:
        email = self.cleaned_data.get("email")
        password = self.cleaned_data.get("password")
        if email and password:
            try:
                validate_password(password, user=User(email=email))
            except ValidationError as error:
                self.add_error("password", error)
        return self.cleaned_data

    def signup(self, request: HttpRequest, user: User) -> None:
        """Nothing to add to the user; allauth requires the method."""


class UserAdminChangeForm(admin_forms.UserChangeForm[User]):
    class Meta(admin_forms.UserChangeForm.Meta):
        model = User
        error_messages = {
            "email": {"unique": "A user with this email already exists."},
        }

    def clean_email(self) -> str:
        return _clean_unique_email(self)


class UserAdminCreationForm(admin_forms.AdminUserCreationForm[User]):
    """Admin-only user creation; API signup goes through allauth headless."""

    class Meta(admin_forms.AdminUserCreationForm.Meta):
        model = User
        fields = ("email",)
        error_messages = {
            "email": {"unique": "A user with this email already exists."},
        }

    def clean_email(self) -> str:
        return _clean_unique_email(self)
