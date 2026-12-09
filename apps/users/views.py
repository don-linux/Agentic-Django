from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from allauth.headless.account.inputs import ResetPasswordInput
from allauth.headless.account.views import ManagePhoneView
from allauth.headless.account.views import ResetPasswordView
from allauth.headless.base.response import AuthenticationResponse
from django.http import HttpResponseNotAllowed

if TYPE_CHECKING:
    from django.http import HttpRequest
    from django.http import HttpResponse
    from django.http import HttpResponseBase


class PhoneView(ManagePhoneView):
    """
    allauth's account/phone view, without its 500 on unhandled methods.

    allauth only sets self.user for GET, POST or a signed-in user, then reads it
    for the rate limit. See docs/auth/phone.md.
    """

    _METHODS = ("GET", "POST")

    @override
    def dispatch(
        self, request: HttpRequest, *args: object, **kwargs: object
    ) -> HttpResponseBase:
        if request.method in self._METHODS:
            return super().dispatch(request, *args, **kwargs)
        if not request.user.is_authenticated:
            return AuthenticationResponse(request)
        return HttpResponseNotAllowed(self._METHODS)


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
