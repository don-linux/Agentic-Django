"""406 only answers a route that exists, after the 405 and OPTIONS.

Each operation produces the media types its 2xx responses declare (JSON, or
HTML for the docs page), and the Accept header is read whole by RFC 9110's
rules (docs/DECISIONS.md#api-contract). A path that matches
no route is Django's 404 whatever the Accept says. One example of each rule;
test_negotiation_properties.py covers the combinations of the Accept header.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from django.test import Client

NOT_FOUND = {"code": "not_found", "detail": "Not Found"}
NOT_ACCEPTABLE = {
    "code": "not_acceptable",
    "detail": "Could not satisfy the request Accept header.",
}


ME = "/api/v1/users/me/"


@pytest.mark.django_db
def test_a_path_that_is_not_a_route_is_404_whatever_the_accept(
    client: Client, user_client: Client
) -> None:
    for caller in (client, user_client):
        response = caller.get("/api/v1/nothing/", headers={"Accept": "text/html"})
        assert response.status_code == HTTPStatus.NOT_FOUND
        assert response.json() == NOT_FOUND


@pytest.mark.django_db
def test_a_route_that_exists_still_refuses_an_accept_it_cannot_produce(
    client: Client, user_client: Client
) -> None:
    # The negative case: the 404 is for paths without a route, not a way around
    # the 406, which comes before authentication.
    for caller in (client, user_client):
        response = caller.get(ME, headers={"Accept": "text/html"})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE
        assert response.json() == NOT_ACCEPTABLE


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("method", "status"),
    [
        ("PUT", HTTPStatus.METHOD_NOT_ALLOWED),
        ("OPTIONS", HTTPStatus.OK),
        ("GET", HTTPStatus.NOT_ACCEPTABLE),
    ],
)
def test_the_405_and_options_come_before_the_406(
    client: Client, user_client: Client, method: str, status: int
) -> None:
    # As Django and Ninja dispatch: an unknown method is 405 before anything
    # else, and OPTIONS has no body to negotiate. Only a method that renders
    # the route's media type can be 406, also when anonymous.
    for caller in (client, user_client):
        response = caller.generic(method, ME, headers={"Accept": "text/html"})
        assert response.status_code == status, method


@pytest.mark.django_db
def test_an_empty_accept_is_406(client: Client, admin_client: Client) -> None:
    # A present but empty Accept offers no media type, so it matches nothing
    # the route renders: 406 before authentication and the staff check.
    for caller in (client, admin_client):
        response = caller.get(ME, headers={"Accept": ""})
        assert response.status_code == HTTPStatus.NOT_ACCEPTABLE
        assert response.json() == NOT_ACCEPTABLE


@pytest.mark.django_db
def test_no_accept_is_not_406(admin_client: Client) -> None:
    # The negative case: no Accept header is */*.
    assert admin_client.get(ME).status_code == HTTPStatus.OK
