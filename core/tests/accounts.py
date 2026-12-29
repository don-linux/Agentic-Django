"""Callers for tests: a user logged in like an app client, and another server."""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING, TypedDict, Unpack

from allauth.account.models import EmailAddress
from allauth.idp.oidc.adapter import get_adapter
from allauth.idp.oidc.models import Client as OAuthClient
from allauth.usersessions.models import UserSession
from django.contrib.sessions.backends.db import SessionStore
from django.core import mail
from django.test import Client

from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from apps.users.models import User
    from core.tests.responses import ClientResponse

LOGIN_URL = "/_allauth/app/v1/auth/login"
CLIENT_LOGIN_URL = "/identity/o/api/token"
# The logger of account security events (docs/security.md#security-events).
SECURITY_LOGGER = "apps.users.security"
# A verification or reset code on a line of its own, as the emails show it.
CODE = re.compile(r"(?m)^([A-Z0-9]{4}-[A-Z0-9]{4})$")


class UserFields(TypedDict, total=False):
    """The User fields a test sets besides the email and password."""

    name: str
    is_staff: bool
    is_superuser: bool


def verified_user(
    email: str, *, password: str = PASSWORD, **fields: Unpack[UserFields]
) -> User:
    """Create a user whose primary email is verified, as after signup."""
    return verify_email(UserFactory.create(email=email, password=password, **fields))


def verify_email(user: User) -> User:
    """Give `user` a verified primary email, as after signup."""
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=True
    )
    return user


def post_login(email: str, password: str) -> ClientResponse:
    """POST a login to allauth headless, as an app client does; return the response."""
    return Client().post(
        LOGIN_URL,
        {"email": email, "password": password},
        content_type="application/json",
    )


def log_in(user: User, password: str = PASSWORD) -> str:
    """Log `user` in through allauth headless and return its X-Session-Token."""
    response = post_login(user.email, password)
    assert response.status_code == HTTPStatus.OK, response.content
    return response.json()["meta"]["session_token"]


def token_for(user: User) -> str:
    """Give `user` the test password and a verified email; return its login token."""
    user.set_password(PASSWORD)
    user.save(update_fields=["password"])
    return log_in(verify_email(user))


def session_token(email: str, **fields: Unpack[UserFields]) -> str:
    """Create a user with a verified email, log it in and return its X-Session-Token."""
    return log_in(verified_user(email, **fields))


def oauth_client(*scopes: str) -> tuple[str, str]:
    """Create the client of another server, and return its id and secret."""
    secret = get_adapter().generate_client_secret()
    client = OAuthClient(
        name="ERP",
        scopes="\n".join(scopes),
        default_scopes="\n".join(scopes),
        grant_types=OAuthClient.GrantType.CLIENT_CREDENTIALS,
    )
    client.set_secret(secret)
    client.save()
    return client.pk, secret


def post_client_login(client_id: str, secret: str) -> ClientResponse:
    """POST a client's credentials, as another server does; return the response."""
    return Client().post(
        CLIENT_LOGIN_URL,
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": secret,
        },
    )


def client_token(*scopes: str) -> str:
    """Create a client with these scopes and return its access token."""
    return post_client_login(*oauth_client(*scopes)).json()["access_token"]


def stored_session(user: User) -> str:
    """Store what a login leaves behind, without a request; return the session key."""
    store = SessionStore()
    store["_auth_user_id"] = str(user.pk)
    store.create()
    assert store.session_key is not None
    # allauth's row for it (docs/security.md#session-list).
    UserSession.objects.create(
        user=user, session_key=store.session_key, ip="127.0.0.1", user_agent="test"
    )
    return store.session_key


def emailed_code(message: mail.EmailMessage | None = None) -> str:
    """Return the code in `message`, by default the last email sent."""
    body = str((message or mail.outbox[-1]).body)
    match = CODE.search(body)
    assert match is not None, body
    return match.group(1)
