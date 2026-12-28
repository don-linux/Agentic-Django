"""How a client signs in to the API: a session token, a cookie or a client token."""

from typing import TYPE_CHECKING
from typing import override

from allauth.headless.contrib.ninja.security import (
    XSessionTokenAuth as AllauthXSessionTokenAuth,
)
from allauth.idp.oidc.contrib.ninja.security import TokenAuth
from django.http import HttpRequest
from ninja.security import SessionAuth

if TYPE_CHECKING:
    from allauth.idp.oidc.models import Token


class SessionToken(AllauthXSessionTokenAuth):
    """
    The X-Session-Token of allauth's app client: mobile apps, desktop, servers.

    allauth's class, plus the attributes Ninja publishes in the OpenAPI schema.
    """

    openapi_in = "header"
    openapi_name = "X-Session-Token"
    openapi_description = (
        "Mobile and other non-browser clients: `meta.session_token` of a login "
        "under /_allauth/app/v1/."
    )


class SessionCookie(SessionAuth):
    """
    The session cookie of allauth's browser client, of the admin and of Swagger.

    Ninja's class, except that a request without a session is a 401: Ninja checks
    CSRF first, so a client whose token expired would get a CSRF 403 on a write
    and never learn that it must log in (vitalik/django-ninja#1464).
    """

    openapi_description = (
        "Browser clients: the cookie of a login under /_allauth/browser/v1/. "
        "POST, PUT, PATCH and DELETE also need the CSRF token in X-CSRFToken."
    )

    @override
    def __call__(self, request: HttpRequest) -> object:
        if not request.user.is_authenticated:
            return None
        return super().__call__(request)


class ClientToken(TokenAuth):
    """
    The access token of another server, for the operations that name a scope.

    `auth=ClientToken(scope="stock:read")`. allauth's class, plus the attributes
    Ninja publishes in the OpenAPI schema. See docs/clients.md#another-server.
    """

    openapi_type = "http"
    openapi_scheme = "bearer"
    openapi_description = "Servers: an access token of POST /identity/o/api/token."


class ClientRequest(HttpRequest):
    """The request of an operation with ClientToken: no user, but a client."""

    auth: Token


# The token first: Ninja stops at the first one that returns a user, so a request
# with a token never reaches the CSRF check of a cookie it also carries.
API_AUTH: list[SessionToken | SessionCookie] = [SessionToken(), SessionCookie()]
