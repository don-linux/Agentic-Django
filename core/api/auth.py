"""API authentication: allauth X-Session-Token first, then Django session."""

from typing import TYPE_CHECKING
from typing import override

from allauth.headless.contrib.ninja.security import (
    XSessionTokenAuth as AllauthXSessionTokenAuth,
)
from ninja.security.session import SessionAuthIsStaff

if TYPE_CHECKING:
    from django.http import HttpRequest

# The X-Session-Token first: Ninja stops at the first auth that returns a user
# (ninja/operation.py, _run_authentication), so a token request that also
# carries a session cookie never reaches django_auth's CSRF check
# (vitalik/django-ninja#1464, docs/typing.md#django-ninja-mechanisms).


class XSessionTokenAuth(AllauthXSessionTokenAuth):
    """allauth's X-Session-Token auth for Ninja, published as an apiKey header.

    Ninja publishes the openapi_* attributes as the security scheme, named
    after the class (ninja/security/base.py, ninja/openapi/schema.py).
    """

    openapi_type = "apiKey"
    openapi_in = "header"
    openapi_name = "X-Session-Token"
    openapi_description = "X-Session-Token authentication"


class cookieAuth(SessionAuthIsStaff):  # noqa: N801
    """Staff session for the admin and Swagger.

    Ninja's SessionAuthIsStaff: a staff member or a superuser. Every other
    client sends X-Session-Token. Imported from ninja.security.session, whose
    __all__ lists it; ninja.security leaves it out of its own (1.8.0).
    Lower camel case: the class name is the security scheme's name in the
    contract (docs/openapi.json).
    """

    openapi_type = "apiKey"
    openapi_in = "cookie"
    # No openapi_name: APIKeyBase.__init__ sets it from param_name, which is
    # settings.SESSION_COOKIE_NAME (ninja/security/apikey.py, session.py).
    openapi_description = (
        "Staff session for the admin and Swagger only. The cookie name is "
        "SESSION_COOKIE_NAME (`sessionid` locally, `__Host-sessionid` in "
        "production). PATCH, POST, PUT and DELETE also require CSRF."
    )

    @override
    def __call__(self, request: HttpRequest) -> object:
        # Ninja checks CSRF before authenticate() runs, so a request without a
        # staff session gets no user here first: a write without valid
        # credentials is a 401, not a CSRF 403 (vitalik/django-ninja#1464). With
        # one, SessionAuthIsStaff runs as Ninja ships it: cookie, CSRF and
        # csrf_exempt. authenticate() reads request.user, not the key.
        if self.authenticate(request, None) is None:
            return None
        return super().__call__(request)


x_session_token_auth = XSessionTokenAuth()
django_auth = cookieAuth()
API_AUTH: list[XSessionTokenAuth | cookieAuth] = [x_session_token_auth, django_auth]
