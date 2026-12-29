from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from allauth.account.adapter import get_adapter as get_account_adapter
from allauth.headless.account.views import ChangePasswordView
from allauth.headless.account.views import ManageEmailView
from allauth.headless.account.views import ManagePhoneView
from allauth.headless.account.views import SignupView as AllauthSignupView
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import IntegrityError
from django.db import transaction
from django.utils.decorators import method_decorator
from django.views.decorators.http import require_http_methods

from apps.users.selectors import user_lock
from apps.users.signals import log_security_event
from apps.users.signals import public_id

if TYPE_CHECKING:
    from allauth.headless.account.inputs import ChangePasswordInput
    from django.http import HttpRequest
    from django.http import HttpResponse
    from django.http import HttpResponseBase

# The two constraints that keep one account per address (apps/users/models.py).
_EMAIL_CONSTRAINTS = frozenset({"users_user_email_key", "users_user_email_ci_uniq"})


def _email_taken(
    view: AllauthSignupView | ManageEmailView, error: IntegrityError
) -> HttpResponse:
    """Answer allauth's 400 email_taken, or raise `error` if it is another one."""
    # psycopg reports the constraint in the diagnostics of the error it raised.
    diag = getattr(error.__cause__, "diag", None)
    if getattr(diag, "constraint_name", None) not in _EMAIL_CONSTRAINTS:
        raise error
    view.input.add_error("email", get_account_adapter().validation_error("email_taken"))
    return view.handle_invalid_input(view.input)


class SignupView(AllauthSignupView):
    """
    allauth's auth/signup view, without its 500 when two signups race.

    allauth checks that the address is free, then inserts the user. Of two signups
    that both pass the check, the unique constraint refuses the second.
    """

    @override
    def post(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponse:
        try:
            return super().post(request, *args, **kwargs)
        except IntegrityError as error:
            return _email_taken(self, error)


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
                if isinstance(request.user, AbstractBaseUser):
                    user_lock(user=request.user)
                return super().patch(request, *args, **kwargs)
        except IntegrityError as error:
            return _email_taken(self, error)


class PasswordChangeView(ChangePasswordView):
    """
    allauth's account/password/change view, with a security event for a wrong
    current password: a guess by whoever holds the session, for which allauth sends
    no signal. See docs/security.md#security-events.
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
                "current_password_rejected", user_id=public_id(request.user)
            )
        return response


@method_decorator(require_http_methods(["GET", "POST"]), name="dispatch")
class PhoneView(ManagePhoneView):
    """
    allauth's account/phone view, without its 500 for an anonymous request with a
    method it does not have (allauth 65.23.4).
    """
