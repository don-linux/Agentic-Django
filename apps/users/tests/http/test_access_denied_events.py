"""A refused request (403) is a security event naming the account, if any.

See docs/security.md#security-events.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
from django.test import Client
from django.test import RequestFactory
from django.urls import reverse

from apps.users.models import User
from core.access_denied import access_denied
from core.tests.accounts import SECURITY_LOGGER
from core.tests.accounts import session_token

pytestmark = pytest.mark.django_db

DOCS_URL = "/api/v1/docs/"


def _denials(security_events: pytest.LogCaptureFixture) -> list[tuple[str, str]]:
    return [
        (r.levelname, r.__dict__["user_id"])
        for r in security_events.records
        if r.name == SECURITY_LOGGER
        and r.__dict__["security_event"] == "permission_denied"
    ]


def test_a_user_refused_the_staff_docs_is_logged_by_public_id(
    security_events: pytest.LogCaptureFixture,
) -> None:
    token = session_token("a@example.com")
    security_events.clear()

    response = Client().get(DOCS_URL, HTTP_X_SESSION_TOKEN=token)

    assert response.status_code == HTTPStatus.FORBIDDEN
    public_id = str(User.objects.get(email="a@example.com").public_id)
    assert _denials(security_events) == [("WARNING", public_id)]


def test_an_anonymous_csrf_failure_is_logged_without_an_account(
    security_events: pytest.LogCaptureFixture,
) -> None:
    response = Client(enforce_csrf_checks=True).post(
        reverse("admin:login"), {"username": "a@example.com", "password": "x"}
    )

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert _denials(security_events) == [("WARNING", "-")]


def test_other_refusals_are_not_permission_denied_events(
    security_events: pytest.LogCaptureFixture,
) -> None:
    token = session_token("a@example.com")

    assert Client().get(DOCS_URL).status_code == HTTPStatus.UNAUTHORIZED
    assert (
        Client().get("/api/v1/users/nope/", HTTP_X_SESSION_TOKEN=token).status_code
        == HTTPStatus.NOT_FOUND
    )
    assert _denials(security_events) == []


def test_a_refusal_before_authentication_names_no_account(
    security_events: pytest.LogCaptureFixture,
) -> None:
    # A middleware that refuses ahead of AuthenticationMiddleware leaves the
    # request with no `user` at all.
    request = RequestFactory().get(DOCS_URL)
    assert not hasattr(request, "user")

    access_denied.send(sender=None, request=request)

    assert _denials(security_events) == [("WARNING", "-")]
