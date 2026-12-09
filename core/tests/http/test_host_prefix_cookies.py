"""Production cookies meet the `__Host-` prefix rules (docs/security.md#https).

A browser drops a `__Host-` cookie unless it is `Secure`, has `Path=/` and no
`Domain` (RFC 6265bis, cookie name prefixes), so a cookie that breaks one of
them would sign every staff member out of the admin.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.account.models import EmailAddress
from django.test import Client
from django.urls import reverse

from apps.users.tests.factories import UserFactory
from core.tests.credentials import PASSWORD
from core.tests.production_settings import load_production_settings

if TYPE_CHECKING:
    from http.cookies import Morsel

    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

# What production sets; the cookie path and domain come from base.py, which
# production and these tests share.
_COOKIE_SETTINGS = (
    "SESSION_COOKIE_NAME",
    "SESSION_COOKIE_SECURE",
    "CSRF_COOKIE_NAME",
    "CSRF_COOKIE_SECURE",
)


def _accepted_as_host_cookie(name: str, morsel: Morsel[str]) -> bool:
    return (
        name.startswith("__Host-")
        and bool(morsel["secure"])
        and morsel["path"] == "/"
        and not morsel["domain"]
    )


def test_an_admin_login_sets_host_prefixed_session_and_csrf_cookies(
    settings: Settings,
) -> None:
    for name, value in load_production_settings(*_COOKIE_SETTINGS).items():
        setattr(settings, name, value)
    staff = UserFactory.create(
        email="staff@example.com", password=PASSWORD, is_staff=True
    )
    EmailAddress.objects.create(
        user=staff, email=staff.email, primary=True, verified=True
    )
    client = Client(enforce_csrf_checks=True)
    csrf = client.get(reverse("admin:login"), secure=True).cookies[
        settings.CSRF_COOKIE_NAME
    ]

    response = client.post(
        reverse("admin:login"),
        {
            "username": staff.email,
            "password": PASSWORD,
            "csrfmiddlewaretoken": csrf.value,
        },
        secure=True,
        headers={"referer": "https://testserver/"},
    )

    assert response.status_code == HTTPStatus.FOUND
    session = response.cookies[settings.SESSION_COOKIE_NAME]
    assert _accepted_as_host_cookie(settings.SESSION_COOKIE_NAME, session)
    assert _accepted_as_host_cookie(settings.CSRF_COOKIE_NAME, csrf)
