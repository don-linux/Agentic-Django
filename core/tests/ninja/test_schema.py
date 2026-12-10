"""The schema and the docs are Ninja's own views, staff-only by session or by
X-Session-Token through NinjaAPI(docs_decorator=...)
(docs/DECISIONS.md#api-contract)."""

from __future__ import annotations

import json
import re
from http import HTTPStatus
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from core.tests.accounts import session_token

NOT_AUTHENTICATED = {
    "code": "not_authenticated",
    "detail": "Unauthorized",
}
PERMISSION_DENIED = {
    "code": "permission_denied",
    "detail": "Forbidden",
}
# Ninja's URL names for the schema and the docs (ninja/openapi/urls.py).
SCHEMA = "api:openapi-json"
DOCS = "api:openapi-view"


@pytest.mark.django_db
@pytest.mark.parametrize("route", [SCHEMA, DOCS])
def test_the_route_is_staff_only_by_session(
    client: Client, user_client: Client, admin_client: Client, route: str
) -> None:
    url = reverse(route)

    anonymous = client.get(url)
    assert anonymous.status_code == HTTPStatus.UNAUTHORIZED
    assert anonymous["WWW-Authenticate"] == "X-Session-Token"
    assert anonymous.json() == NOT_AUTHENTICATED

    not_staff = user_client.get(url)
    assert not_staff.status_code == HTTPStatus.FORBIDDEN
    assert not_staff.json() == PERMISSION_DENIED

    assert admin_client.get(url).status_code == HTTPStatus.OK


@pytest.mark.django_db
@pytest.mark.parametrize("route", [SCHEMA, DOCS])
def test_the_route_is_staff_only_by_x_session_token(route: str) -> None:
    url = reverse(route)

    staff_token = session_token("staff@example.com", is_staff=True)
    staff = Client().get(url, headers={"X-Session-Token": staff_token})
    assert staff.status_code == HTTPStatus.OK

    member_token = session_token("member@example.com")
    not_staff = Client().get(url, headers={"X-Session-Token": member_token})
    assert not_staff.status_code == HTTPStatus.FORBIDDEN
    assert not_staff.json() == PERMISSION_DENIED

    bogus = Client().get(url, headers={"X-Session-Token": "bogus"})
    assert bogus.status_code == HTTPStatus.UNAUTHORIZED
    assert bogus["WWW-Authenticate"] == "X-Session-Token"
    assert bogus.json() == NOT_AUTHENTICATED


@pytest.mark.django_db
def test_the_docs_page_carries_the_csrf_token_of_the_staff_session(
    admin_client: Client,
) -> None:
    # Swagger's "Try it out" sends the session's CSRF token from the page
    # (ninja/swagger.html), which only a page rendered with the request has.
    page = admin_client.get(reverse(DOCS))
    token = re.search(r'data-csrf-token="([^"]*)"', page.content.decode())
    assert token is not None
    assert token.group(1)
    assert settings.CSRF_COOKIE_NAME in page.cookies
    # The schema is JSON: it asks for no token.
    schema = admin_client.get(reverse(SCHEMA))
    assert schema.status_code == HTTPStatus.OK
    assert settings.CSRF_COOKIE_NAME not in schema.cookies


NOT_ACCEPTABLE = {
    "code": "not_acceptable",
    "detail": "Could not satisfy the request Accept header.",
}


@pytest.mark.django_db
def test_the_schema_refuses_an_accept_it_cannot_produce(
    client: Client, user_client: Client, admin_client: Client
) -> None:
    # Ninja serves the schema as JSON only, and the 406 comes before the staff
    # check, for everyone. The other media types are rows of the table in
    # test_negotiation_properties.py.
    url = reverse(SCHEMA)
    for caller in (client, user_client, admin_client):
        response = caller.get(url, headers={"Accept": "text/html"})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE
        assert response.json() == NOT_ACCEPTABLE


@pytest.mark.parametrize("route", [SCHEMA, DOCS])
def test_the_route_allows_get_head_and_options_only(client: Client, route: str) -> None:
    # Ninja's views are not in the OpenAPI document: their one operation is
    # spelled out for ApiContractMiddleware (core.api.negotiation._DOCS_ROUTES).
    url = reverse(route)
    assert client.options(url)["Allow"] == "GET, HEAD, OPTIONS"
    assert client.patch(url)["Allow"] == "GET, HEAD, OPTIONS"


@pytest.mark.django_db
def test_the_docs_page_refuses_an_accept_it_cannot_produce(
    client: Client, user_client: Client, admin_client: Client
) -> None:
    # The docs page is HTML only (_DOCS_ROUTES): JSON is a 406, before the staff
    # check, for everyone.
    url = reverse(DOCS)
    for caller in (client, user_client, admin_client):
        response = caller.get(url, headers={"Accept": "application/json"})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE
        assert response.json() == NOT_ACCEPTABLE


@pytest.mark.django_db
def test_the_schema_is_the_committed_contract_as_json(admin_client: Client) -> None:
    # Ninja's openapi_json view: the same document as docs/openapi.json.
    response = admin_client.get(reverse(SCHEMA), headers={"Accept": "application/json"})
    committed = Path(settings.BASE_DIR, "docs", "openapi.json").read_text()
    assert response.status_code == HTTPStatus.OK
    assert response["Content-Type"] == "application/json"
    assert response.json() == json.loads(committed)
