from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.headless.account.inputs import ResetPasswordInput
from allauth.headless.account.views import ChangePasswordView
from allauth.headless.account.views import ManageEmailView
from allauth.headless.account.views import ResetPasswordView
from allauth.headless.account.views import SignupView as AllauthSignupView
from django.db import IntegrityError
from django.db import transaction

from apps.users.signals import log_security_event

if TYPE_CHECKING:
    from allauth.headless.account.inputs import ChangePasswordInput
    from django.http import HttpRequest
    from django.http import HttpResponse
    from django.http import HttpResponseBase


class PasswordResetView(ResetPasswordView):
    """
    allauth's auth/password/reset view, without its 500 for an unknown address.

    A code reset requested for an address with no account leaves a pending flow
    with no user and no code. allauth's GET then checks the key against no code
    and raises, so a 500 there and a 400 for a real account told which addresses
    have one. This GET answers both alike. See docs/api.md#out-of-scope-_allauth.
    """

    @override
    def get(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponse:
        if self.process is not None and self.process.user is None:
            key = request.headers.get("X-Password-Reset-Key", "")
            # No key matches the empty code: the answer a wrong code gets for a
            # real account, which counts the attempt the same way. The password
            # is only there so that the key is the one field that fails.
            return self.handle_invalid_input(
                ResetPasswordInput(
                    {"key": key, "password": "x"}, code=self.process.code
                ),
            )
        return super().get(request, *args, **kwargs)


# The two constraints that keep one account per address (apps/users/models.py).
_EMAIL_CONSTRAINTS = frozenset({"users_user_email_key", "users_user_email_ci_uniq"})


def _violated_constraint(error: IntegrityError) -> str | None:
    # psycopg reports the constraint in the diagnostics of the error it raised.
    diag = getattr(error.__cause__, "diag", None)
    return getattr(diag, "constraint_name", None)


class SignupView(AllauthSignupView):
    """
    allauth's auth/signup view, without its 500 when two signups race.

    allauth checks that the address is free, then inserts the user. Two signups
    for one address can both pass the check; the unique constraint then refuses
    the second insert, which was a 500 while the first got 401 pending
    verification. The signup runs in a transaction, and a signup that loses the
    race is validated again: it now sees the account and gets allauth's answer
    for an address that is taken, the same 401 and an "account already exists"
    email. See docs/api.md#out-of-scope-_allauth.
    """

    @override
    def post(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponse:
        try:
            with transaction.atomic():
                return super().post(request, *args, **kwargs)
        except IntegrityError as error:
            if _violated_constraint(error) not in _EMAIL_CONSTRAINTS:
                raise
        invalid = self.handle_input(self.data)
        if invalid is not None:
            return invalid
        return super().post(request, *args, **kwargs)


class EmailView(ManageEmailView):
    """
    allauth's account/email view, without its 500 for a primary address that
    another account signs in with.

    allauth lets a user add and verify an address that another account signed
    up with but never verified, since an unverified address claims nothing. Making
    it primary then copies it to User.email, which is unique, so the save failed
    after allauth had already moved the primary flag: a 500, and a user whose
    primary address was no longer their User.email. The change now runs in a
    transaction, and that case answers allauth's 400 email_taken with nothing
    changed. See docs/api.md#out-of-scope-_allauth.
    """

    @override
    def patch(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponse:
        try:
            with transaction.atomic():
                return super().patch(request, *args, **kwargs)
        except IntegrityError as error:
            if _violated_constraint(error) not in _EMAIL_CONSTRAINTS:
                raise
        self.input.add_error(
            "email", get_account_adapter().validation_error("email_taken")
        )
        return self.handle_invalid_input(self.input)


class PasswordChangeView(ChangePasswordView):
    """
    allauth's account/password/change view, with a security event for a wrong
    current password.

    A wrong current password is a failed sign-in by whoever holds the session
    token, guessing the password the change asks for. allauth sends no signal
    for it, so guessing at its change_password rate (5 a minute per user) left
    no security event. See docs/security.md#security-events.
    """

    @override
    def handle(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponseBase:
        response = super().handle(request, *args, **kwargs)
        # Unset when the rate limit refused the request before any input.
        submitted: ChangePasswordInput | None = getattr(self, "input", None)
        if submitted is not None and submitted.has_error(
            "current_password", "enter_current_password"
        ):
            log_security_event(
                "current_password_rejected",
                user_id=getattr(request.user, "public_id", None),
            )
        return response
