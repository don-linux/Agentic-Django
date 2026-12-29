"""allauth's browser client: the session in a cookie, writes with a CSRF token."""

from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.test import Client
from django.urls import resolve

from config.urls import ALLAUTH_OVERRIDES
from core.tests.accounts import emailed_code
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from core.tests.responses import ClientResponse

pytestmark = pytest.mark.django_db

AUTH = "/_allauth/browser/v1/auth"
ACCOUNT = "/_allauth/browser/v1/account"
ME_URL = "/api/v1/users/me/"
EMAIL = "browser@example.com"
NEW_PASSWORD = "Another-H0rse-Battery"


class Browser:
    """A page on the API's origin: it keeps cookies and echoes the CSRF one."""

    def __init__(self) -> None:
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/_allauth/browser/v1/config")

    def send(self, method: str, url: str, data: object = None) -> ClientResponse:
        return self.client.generic(
            method,
            url,
            "" if data is None else json.dumps(data),
            content_type="application/json",
            headers={"X-CSRFToken": self.client.cookies["csrftoken"].value},
        )


def test_a_browser_signs_up_uses_the_api_and_logs_out() -> None:
    browser = Browser()

    signup = browser.send(
        "POST", f"{AUTH}/signup", {"email": EMAIL, "password": PASSWORD}
    )
    assert signup.status_code == HTTPStatus.UNAUTHORIZED
    verified = browser.send("POST", f"{AUTH}/email/verify", {"key": emailed_code()})
    assert verified.status_code == HTTPStatus.OK
    # The credential is the cookie, which scripts cannot read; no token leaves.
    assert browser.client.cookies["sessionid"]["httponly"] is True
    assert "session_token" not in verified.json()["meta"]

    renamed = browser.send("PATCH", ME_URL, {"name": "Browser"})
    assert renamed.status_code == HTTPStatus.OK
    assert browser.client.get(ME_URL).json()["name"] == "Browser"

    assert browser.send("DELETE", f"{AUTH}/session").status_code == (
        HTTPStatus.UNAUTHORIZED
    )
    assert browser.client.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED


def test_a_password_change_keeps_this_browser_and_ends_the_other_sessions() -> None:
    verified_user(EMAIL)
    here, elsewhere = Browser(), Browser()
    for browser in (here, elsewhere):
        browser.send("POST", f"{AUTH}/login", {"email": EMAIL, "password": PASSWORD})

    here.send(
        "POST",
        f"{ACCOUNT}/password/change",
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
    )

    assert here.client.get(ME_URL).status_code == HTTPStatus.OK
    assert elsewhere.client.get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    listed = here.client.get(f"{AUTH}/sessions").json()["data"]
    assert [session["is_current"] for session in listed] == [True]


def test_a_login_from_another_site_is_refused() -> None:
    verified_user(EMAIL)

    browser = Browser()
    browser.client.defaults["HTTP_ORIGIN"] = "https://other.example.net"

    # With a valid CSRF cookie and token: only the origin is wrong.
    response = browser.send(
        "POST", f"{AUTH}/login", {"email": EMAIL, "password": PASSWORD}
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert response.json()["code"] == "permission_denied"


@pytest.mark.parametrize("client_name", ["app", "browser"])
@pytest.mark.parametrize("route", ALLAUTH_OVERRIDES)
def test_both_clients_get_the_views_the_project_replaces(
    client_name: str, route: str
) -> None:
    match = resolve(f"/_allauth/{client_name}/v1/{route}")

    # allauth's own routes are named; an unnamed one shows its class.
    assert match.view_name == f"apps.users.views.{ALLAUTH_OVERRIDES[route].__name__}"
