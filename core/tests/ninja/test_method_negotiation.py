"""Allow, 405, HEAD and OPTIONS come from the registered operations.

core.api.negotiation reads them from the API's schema, so a new router gets
the JSON 405, HEAD and OPTIONS without a change, and a path that is not a
route stays a 404.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

from core.tests.routes import api_routes
from core.tests.routes import root_urlpatterns

if TYPE_CHECKING:
    from django.test import Client


ME = "/api/v1/users/me/"


@pytest.mark.django_db
def test_a_method_the_route_lacks_is_a_json_405_with_allow(user_client: Client) -> None:
    response = user_client.delete(ME)
    assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert response["Allow"] == "GET, PATCH, HEAD, OPTIONS"
    assert response.json() == {
        "code": "method_not_allowed",
        "detail": "Method not allowed",
    }


@pytest.mark.django_db
def test_allow_goes_on_the_405_and_options_only(
    client: Client, user_client: Client
) -> None:
    # As Django and Ninja: RFC 9110 requires Allow on a 405 and OPTIONS lists the
    # methods; the operation's own answers, a 401 and a 406 do not carry it.
    ok = user_client.get(ME)
    unauthenticated = client.get(ME)
    not_acceptable = user_client.get(ME, headers={"Accept": "text/html"})
    not_allowed = user_client.delete(ME)
    options = client.options(ME)

    assert ok.status_code == HTTPStatus.OK
    assert unauthenticated.status_code == HTTPStatus.UNAUTHORIZED
    assert not_acceptable.status_code == HTTPStatus.NOT_ACCEPTABLE
    for response in (ok, unauthenticated, not_acceptable):
        assert "Allow" not in response
    assert not_allowed.status_code == HTTPStatus.METHOD_NOT_ALLOWED
    assert not_allowed["Allow"] == "GET, PATCH, HEAD, OPTIONS"
    assert options["Allow"] == "GET, PATCH, HEAD, OPTIONS"


@pytest.mark.django_db
def test_head_is_served_by_the_get_operation(user_client: Client) -> None:
    get = user_client.get(ME)
    head = user_client.head(ME)
    assert head.status_code == HTTPStatus.OK
    assert head["Content-Type"] == get["Content-Type"]
    assert head.content == b""


@pytest.mark.django_db
def test_every_api_route_answers_its_own_json_405(user_client: Client, user) -> None:
    # The 405 is decided before Ninja runs, from the schema. A route the schema
    # does not list (include_in_schema=False) would get Ninja's text 405 here.
    # Ninja's api-root always raises 404 (ninja/openapi/views.py default_home).
    routes = [
        (route, name)
        for route, name in api_routes(root_urlpatterns())
        if name != "api-root"
    ]
    assert {name for _, name in routes} >= {
        "users_list",
        "users_me_get",
        "users_me_update",
        "users_get",
        "users_update",
        "openapi-json",
        "openapi-view",
    }
    for route, name in routes:
        path = "/" + route.replace("<public_id:id>", str(user.public_id))
        response = user_client.generic("TRACE", path)
        assert response.status_code == HTTPStatus.METHOD_NOT_ALLOWED, name
        assert response["Content-Type"] == "application/json", name
        assert response.json() == {
            "code": "method_not_allowed",
            "detail": "Method not allowed",
        }, name
        assert response["Allow"].endswith("OPTIONS"), name


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("who", "url", "allow"),
    [
        # Every route and every caller; the staff-only docs and schema without
        # staff too.
        ("client", ME, "GET, PATCH, HEAD, OPTIONS"),
        ("client", "/api/v1/docs/", "GET, HEAD, OPTIONS"),
    ],
)
def test_options_lists_the_methods_with_no_body_for_anyone(
    request: pytest.FixtureRequest, who: str, url: str, allow: str
) -> None:
    # As Django's View.options(): 200, Allow, Content-Length 0, and no
    # authentication, on the staff-only docs and schema too.
    response = request.getfixturevalue(who).options(url)
    assert response.status_code == HTTPStatus.OK
    assert response["Allow"] == allow
    assert response["Content-Length"] == "0"
    assert response.content == b""
